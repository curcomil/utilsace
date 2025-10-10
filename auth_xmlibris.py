#!/usr/bin/env python3
# scan_auth.py
import os
import re

ROOT = r"C:\biblio\colecciones_digitales\sw\exist2"
OUT = "auth_scan.txt"
KEYS = ["user", "usr", "pass", "password", "ldap", "auth", "auser", "tomcat-users", "jdbc", "role", "admin", "login"]

EXTS = (".xml", ".properties", ".jsp", ".conf", ".ini", ".yml", ".yaml", ".class", ".java")

def scan_file(path):
    results = []
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for i, line in enumerate(f, start=1):
                if any(k in line.lower() for k in KEYS):
                    results.append((i, line.rstrip()))
    except Exception:
        # para .class no text-parseable; vamos a buscar bytes/claves
        try:
            with open(path, "rb") as f:
                raw = f.read()
                for k in KEYS:
                    if bytes(k, "utf-8") in raw.lower():
                        results.append((0, f"[binary file contains '{k}']"))
                        break
        except Exception:
            pass
    return results

with open(OUT, "w", encoding="utf-8") as out:
    out.write(f"Scan root: {ROOT}\n\n")
    for root, dirs, files in os.walk(ROOT):
        for name in files:
            if name.lower().endswith(EXTS):
                full = os.path.join(root, name)
                hits = scan_file(full)
                if hits:
                    out.write("="*80 + "\n")
                    out.write(f"Archivo: {full}\n")
                    out.write("-"*80 + "\n")
                    for lineno, content in hits[:200]:
                        if lineno:
                            out.write(f"{lineno:5d}: {content}\n")
                        else:
                            out.write(f" BINARY: {content}\n")
    out.write("\nScan complete.\n")
print("Hecho. Revisa auth_scan.txt")
