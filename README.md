# Tessera

Tessera is a small Flask-based artifact registry / project dashboard. It
lets multi-tenant users manage projects, upload artifacts and audit
activity through a small REST API.

## Quick start

```bash
pip install -r requirements.txt
python -m tessera.wsgi
```

## Tests

```bash
pip install -r requirements.txt
pytest -q
```
