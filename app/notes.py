"""The sample feature: notes shared inside one company. It shows the whole pattern: scoped session in, no tenant filter written by hand, capability check, error envelope."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=500)


def create_notes_router(get_db, user) -> APIRouter:
    r = APIRouter(prefix="/notes", tags=["notes"])

    @r.get("")
    def list_notes(u=Depends(user), db=Depends(get_db)):
        from .models import Note
        rows = db.scalars(select(Note).order_by(Note.created_at.desc()).limit(200))  # no tenant filter here: the guard adds it
        return {"notes": [{"id": n.id, "author": n.author, "body": n.body, "created_at": n.created_at.isoformat()} for n in rows]}

    @r.post("", status_code=201)
    def add_note(body: NoteIn, u=Depends(user), db=Depends(get_db)):
        from .models import Note
        n = Note(author=u.email, body=body.body.strip())  # tenant_id is filled in from the session
        if not n.body:
            raise HTTPException(422, "A note cannot be empty.")
        db.add(n)
        db.commit()
        return {"id": n.id}

    @r.delete("/{note_id}", status_code=204)
    def delete_note(note_id: str, u=Depends(user), db=Depends(get_db)):
        from .models import Note
        n = db.get(Note, note_id)  # another company's note is simply not found
        if n is None:
            raise HTTPException(404, "That note does not exist.")
        if n.author != u.email and not u.can("notes.manage"):
            raise HTTPException(403, "Only the author or an administrator can delete a note.")
        db.delete(n)
        db.commit()

    return r
