from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from llm.client import ask_llm
from database import Base, engine, get_db
from models import Document, Requirement, Issue
from nlp.checks import run_rule_checks
from nlp.splitter import split_requirements
from ingestion.extract import extract_text, get_extension, ALLOWED_EXTENSIONS
from llm.analyzer import analyze_batch
from scoring.scorer import score_requirement, get_level
from fastapi.responses import Response
from reports.pdf_report import build_pdf

Base.metadata.create_all(bind=engine)   # creates the tables on startup

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

app = FastAPI(title="ReqGenAI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/documents/upload")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    ext = get_extension(file.filename)
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Only PDF, DOCX and TXT files are supported.")

    data = await file.read()
    if len(data) > MAX_FILE_SIZE:
        raise HTTPException(400, "File is too large (max 10 MB).")

    try:
        text = extract_text(file.filename, data)
    except Exception:
        raise HTTPException(400, "Could not read this file. It may be corrupted.")

    if not text:
        raise HTTPException(400, "No text found. Scanned PDFs are not supported.")

    doc = Document(filename=file.filename, file_type=ext, raw_text=text)
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "characters": len(text),
        "preview": text[:300],
    }


@app.get("/documents")
def list_documents(db: Session = Depends(get_db)):
    docs = db.query(Document).order_by(Document.created_at.desc()).all()
    return [
        {"id": d.id, "filename": d.filename, "status": d.status,
         "overall_score": d.overall_score, "created_at": d.created_at}
        for d in docs
    ]


@app.get("/documents/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    return {"id": doc.id, "filename": doc.filename, "raw_text": doc.raw_text}
@app.post("/documents/{doc_id}/extract")
def extract_requirements(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")

    # remove old requirements if this is run again
    db.query(Requirement).filter(Requirement.document_id == doc_id).delete()

    items = split_requirements(doc.raw_text)
    if not items:
        raise HTTPException(400, "No requirements found in this document.")

    saved = []
    for i, text in enumerate(items, start=1):
        req = Requirement(document_id=doc_id, req_id=f"REQ-{i:03d}", text=text)
        db.add(req)
        saved.append({"req_id": req.req_id, "text": text})

    doc.status = "extracted"
    db.commit()
    return {"document_id": doc_id, "count": len(saved), "requirements": saved}


@app.get("/documents/{doc_id}/requirements")
def get_requirements(doc_id: int, db: Session = Depends(get_db)):
    reqs = (db.query(Requirement)
              .filter(Requirement.document_id == doc_id)
              .order_by(Requirement.id).all())
    return [{"req_id": r.req_id, "text": r.text, "type": r.req_type,
             "score": r.score, "level": r.level} for r in reqs]
@app.post("/documents/{doc_id}/check")
def run_checks(doc_id: int, db: Session = Depends(get_db)):
    reqs = db.query(Requirement).filter(Requirement.document_id == doc_id).all()
    if not reqs:
        raise HTTPException(400, "Extract requirements first.")

    results = []
    for r in reqs:
        # clear old rule-based issues so re-running doesn't duplicate them
        db.query(Issue).filter(
            Issue.requirement_id == r.id,
            Issue.kind.in_(["vague_word", "weak_modal", "missing_shall", "passive_voice"]),
        ).delete(synchronize_session=False)

        found = run_rule_checks(r.text)
        for i in found:
            db.add(Issue(requirement_id=r.id, **i))
        results.append({"req_id": r.req_id, "text": r.text, "issues": found})

    db.commit()
    return {"document_id": doc_id, "checked": len(results), "results": results}
@app.get("/llm-test")
def llm_test():
    return {"reply": ask_llm("Reply with exactly: ReqGenAI connection works")}
@app.post("/documents/{doc_id}/analyze")
def analyze_document(doc_id: int, db: Session = Depends(get_db)):
    reqs = (db.query(Requirement).filter(Requirement.document_id == doc_id)
              .order_by(Requirement.id).all())
    if not reqs:
        raise HTTPException(400, "Extract requirements first.")

    by_id = {r.req_id: r for r in reqs}
    results = []

    # send 10 requirements per request to stay within free-tier limits
    for start in range(0, len(reqs), 10):
        batch = reqs[start:start + 10]
        try:
            analysis = analyze_batch([{"req_id": r.req_id, "text": r.text} for r in batch])
        except Exception as e:
            raise HTTPException(502, f"LLM analysis failed: {e}")

        for a in analysis:
            req = by_id.get(a.get("req_id"))
            if not req:
                continue
            req.req_type = a.get("type")
            req.improved_text = a.get("improved")
            scores = a.get("scores", {})
            req.llm_scores = scores

            # remove old LLM issues, then add the new ones
            db.query(Issue).filter(Issue.requirement_id == req.id,
                                   Issue.kind == "ambiguity").delete(synchronize_session=False)
            for i in a.get("issues", []):
                db.add(Issue(requirement_id=req.id, kind=i.get("kind", "ambiguity"),
                             severity=i.get("severity", "medium"),
                             span=i.get("span"), explanation=i.get("explanation")))
            results.append({"req_id": req.req_id, "type": req.req_type,
                            "scores": scores, "improved": req.improved_text,
                            "issues": a.get("issues", [])})

    doc = db.get(Document, doc_id)
    doc.status = "analyzed"
    db.commit()
    return {"document_id": doc_id, "analyzed": len(results), "results": results}

@app.post("/documents/{doc_id}/score")
def score_document(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    reqs = (db.query(Requirement).filter(Requirement.document_id == doc_id)
              .order_by(Requirement.id).all())
    if not reqs or not any(r.llm_scores for r in reqs):
        raise HTTPException(400, "Run the analyze step first.")

    for r in reqs:
        r.score = score_requirement(r.llm_scores, r.issues)
        r.level = get_level(r.score)

    doc.overall_score = round(sum(r.score for r in reqs) / len(reqs), 1)
    db.commit()

    return {
        "document_id": doc_id,
        "overall_score": doc.overall_score,
        "overall_level": get_level(doc.overall_score),
        "distribution": {lvl: sum(1 for r in reqs if r.level == lvl)
                         for lvl in ("Good", "Moderate", "Poor")},
        "requirements": [{"req_id": r.req_id, "score": r.score, "level": r.level}
                         for r in reqs],
    }
@app.get("/documents/{doc_id}/results")
def get_results(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    reqs = (db.query(Requirement).filter(Requirement.document_id == doc_id)
              .order_by(Requirement.id).all())

    return {
        "document": {"id": doc.id, "filename": doc.filename,
                     "overall_score": doc.overall_score},
        "distribution": {lvl: sum(1 for r in reqs if r.level == lvl)
                         for lvl in ("Good", "Moderate", "Poor")},
        "type_counts": {
            "functional": sum(1 for r in reqs if r.req_type == "functional"),
            "non-functional": sum(1 for r in reqs if r.req_type == "non-functional"),
        },
        "requirements": [{
            "req_id": r.req_id, "text": r.text, "type": r.req_type,
            "score": r.score, "level": r.level,
            "improved": r.improved_text,
            "issues": [{"kind": i.kind, "severity": i.severity,
                        "span": i.span, "explanation": i.explanation}
                       for i in r.issues],
        } for r in reqs],
    }   
@app.get("/documents/{doc_id}/report.pdf")
def download_report(doc_id: int, db: Session = Depends(get_db)):
    doc = db.get(Document, doc_id)
    if not doc:
        raise HTTPException(404, "Document not found.")
    reqs = (db.query(Requirement).filter(Requirement.document_id == doc_id)
              .order_by(Requirement.id).all())
    if not reqs or doc.overall_score is None:
        raise HTTPException(400, "Analyze the document first.")
    pdf_bytes = build_pdf(doc, reqs)
    return Response(
        content=pdf_bytes, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="reqgenai_report_{doc_id}.pdf"'},
    )