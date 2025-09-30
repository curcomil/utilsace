import os

# Configura esto
root_dir = r"C:\Program Files\Apache Software Foundation\Tomcat 8.5"
output_file = os.path.join(root_dir, "estructura_app.txt")
extensiones = {".java", ".jsp", ".xml", ".properties", ".class", ".jar", ".bat"}
excluir = {"node_modules", ".git", "target", "__pycache__"}

with open(output_file, "w", encoding="utf-8") as f:
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Excluir carpetas
        dirnames[:] = [d for d in dirnames if d not in excluir]
        nivel = dirpath.replace(root_dir, "").count(os.sep)
        indent = "    " * nivel
        f.write(f"{indent}{os.path.basename(dirpath)}/\n")
        for file in sorted(filenames):
            if os.path.splitext(file)[1] in extensiones:
                f.write(f"{indent}    {file}\n")

print(f"Árbol generado en: {output_file}")
