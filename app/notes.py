"""The sample feature: notes shared inside one company. It shows the whole pattern: scoped session in, no tenant filter written by hand, capability checks from
the person's role, error envelope."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from .models import Note


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=500)


def create_notes_router(get_db, user) -> APIRouter:
    r = APIRouter(prefix="/notes", tags=["notes"])

    def need(u, cap: str) -> None:
        if not u.can(cap):
            raise HTTPException(403, "Your role does not allow this action.")

    @r.get("")
    def list_notes(u=Depends(user), db=Depends(get_db)):
        need(u, "notes.view")
        rows = db.scalars(select(Note).order_by(Note.created_at.desc()).limit(200))  # no tenant filter here: the guard adds it
        return {"notes": [{"id": n.id, "author": n.author, "body": n.body, "created_at": n.created_at.isoformat()} for n in rows]}

    @r.post("", status_code=201)
    def add_note(body: NoteIn, u=Depends(user), db=Depends(get_db)):
        need(u, "notes.write")
        text = body.body.strip()
        if not text:
            raise HTTPException(422, "A note cannot be empty.")
        n = Note(author=u.email, body=text)  # tenant_id is filled in from the session
        db.add(n)
        db.commit()
        return {"id": n.id}

    @r.delete("/{note_id}", status_code=204)
    def delete_note(note_id: str, u=Depends(user), db=Depends(get_db)):
        need(u, "notes.view")
        n = db.get(Note, note_id)  # another company's note is simply not found
        if n is None:
            raise HTTPException(404, "That note does not exist.")
        if n.author != u.email and not u.can("notes.manage"):
            raise HTTPException(403, "Only the author or an administrator can delete a note.")
        db.delete(n)
        db.commit()

    return r
