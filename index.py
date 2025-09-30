from IPython.display import display, HTML

# HTML de la vista previa
html_preview = """
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Vista previa - Puta Mierda</title>
  <link href="https://fonts.googleapis.com/css2?family=Fira+Sans&family=Shadows+Into+Light&display=swap" rel="stylesheet">
  <style>
    body {
      background-color: #0b0b0b;
      color: #f1f1f1;
      font-family: 'Fira Sans', sans-serif;
      padding: 2rem;
      line-height: 1.6;
    }
    h1 {
      font-family: 'Punktype', sans-serif;
      font-size: 2.5rem;
      text-transform: uppercase;
      color: #e10600;
      margin-bottom: 1rem;
    }
    .intro {
      font-family: 'Shadows Into Light', cursive;
      font-size: 1.3rem;
      color: #ffdddd;
      margin-bottom: 1rem;
    }
    .body {
      font-size: 1rem;
    }
    .quote {
      font-family: 'Shadows Into Light', cursive;
      font-style: italic;
      color: #ffa3a3;
      margin-top: 1rem;
      border-left: 3px solid #e10600;
      padding-left: 1rem;
    }
  </style>
</head>
<body>
  <h1>Puta Mierda</h1>
  <div class="intro">
    Hoy me subí al camión y sentí que todo el mundo me miraba como si yo fuera el error.
  </div>
  <div class="body">
    Trabajo 8 horas, como si alguien realmente necesitara que pasara ahí tanto tiempo.  
    Me dan ganas de decirle a mi jefe que no soy su reloj, pero sonrío y asiento.  
    Estoy harto de fingir que todo está bien.  
  </div>
  <div class="quote">
    “Grito por dentro y me callo por fuera.”
  </div>
</body>
</html>
"""

# Mostrar la vista previa HTML
display(HTML(html_preview))
