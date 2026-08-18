"""
Firestore init — same pattern as Plannr/Bloom.
Expects a service account JSON. On Render, put the JSON contents in an
env var (FIREBASE_CREDENTIALS_JSON) instead of uploading the file.
Locally, drop serviceAccountKey.json in this folder and it'll pick that up.
"""
import os
import json
import firebase_admin
from firebase_admin import credentials, firestore

def init_firestore():
    if not firebase_admin._apps:
        cred_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
        if cred_json:
            cred = credentials.Certificate(json.loads(cred_json))
        else:
            cred = credentials.Certificate("serviceAccountKey.json")
        firebase_admin.initialize_app(cred)
    return firestore.client()

db = init_firestore()
