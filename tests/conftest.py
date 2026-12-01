import json, sys
from pathlib import Path
import pytest, yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "conformance" / "reference"))
SCHEMA_FILES = sorted(ROOT.glob("schemas/*/*.schema.json")) + sorted(ROOT.glob("events/*.schema.json"))

def load(path):
    text = Path(path).read_text(encoding="utf-8")
    return yaml.safe_load(text) if str(path).endswith((".yaml", ".yml")) else json.loads(text)

def _retrieve(uri):
    from urllib.parse import urlparse, unquote
    return Resource.from_contents(load(unquote(urlparse(uri).path)))

def validator(path):
    # Schemas carry no $id, so relative $refs resolve against the file location.
    return Draft202012Validator({"$ref": Path(path).resolve().as_uri()},
                                registry=Registry(retrieve=_retrieve), format_checker=FormatChecker())
