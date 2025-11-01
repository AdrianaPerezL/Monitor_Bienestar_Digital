from flask import Flask, render_template, request, jsonify
from datetime import datetime, timedelta
import json
import os

app = Flask(__name__)

# Archivo para almacenar el historial
HISTORIAL_FILE = 'historial_bienestar.json'

def cargar_historial():
    """Carga el historial desde el archivo JSON."""
    if os.path.exists(HISTORIAL_FILE):
        try:
            with open(HISTORIAL_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return []
    return []

def guardar_historial(historial):
    """Guarda el historial en el archivo JSON."""
    with open(HISTORIAL_FILE, 'w', encoding='utf-8') as f:
        json.dump(historial, f, ensure_ascii=False, indent=2)

def obtener_datos_semana():
    """Obtiene los datos de los últimos 7 días para el gráfico."""
    historial = cargar_historial()
    hoy = datetime.now().date()
    
    # Crear estructura para los últimos 7 días
    datos_semana = []
    for i in range(6, -1, -1):
        fecha = hoy - timedelta(days=i)
        fecha_str = fecha.strftime("%Y-%m-%d")
        
        # Buscar datos del día en el historial
        registro = next((h for h in historial if h.get("fecha") == fecha_str), None)
        
        datos_semana.append({
            "fecha": fecha_str,
            "dia_corto": fecha.strftime("%a"),  # Lun, Mar, Mié, etc.
            "tiempo_pantalla": registro.get("tiempo_pantalla", 0) if registro else 0,
            "indice_bienestar": registro.get("indice_bienestar", 0) if registro else 0,
            "descansos": registro.get("descansos", 0) if registro else 0
        })
    
    return datos_semana

def calcular_metricas(tiempo_pantalla: float, descansos: int):
    """Reproduce la lógica del script original con la regla 20-20-20."""
    nivel_sobrecarga = "Baja"
    recomendacion = "¡Excelente! Mantén tus hábitos saludables."
    bienestar_calculado = 100

    # Evaluación del tiempo total
    if tiempo_pantalla > 6:
        nivel_sobrecarga = "Alta"
        bienestar_calculado -= 50
        recomendacion = "Riesgo alto. Toma un descanso largo ahora."
    elif tiempo_pantalla > 4:
        nivel_sobrecarga = "Media"
        bienestar_calculado -= 25
        recomendacion = "Recuerda hacer pausas. La regla 20-20-20 ayuda."
    else:
        nivel_sobrecarga = "Baja"
        recomendacion = "¡Excelente! Mantén tus hábitos saludables."

    # Regla 20-20-20 a partir de 0.3 horas (≈ 18 min)
    if tiempo_pantalla >= 0.3:
        recomendacion += " 💡 Recuerda: cada 20 minutos aplica la regla 20-20-20."

    # Ajuste por descansos
    bienestar_calculado += descansos * 5
    indice_bienestar = max(0, min(100, bienestar_calculado))

    return {
        "tiempo_pantalla": tiempo_pantalla,
        "descansos": descansos,
        "indice_bienestar": indice_bienestar,
        "nivel_sobrecarga": nivel_sobrecarga,
        "recomendacion": recomendacion
    }

@app.route("/", methods=["GET", "POST"])
def index():
    datos = None
    errores = {}
    default_tiempo = ""
    default_descansos = "2"
    historial = cargar_historial()
    datos_semana = obtener_datos_semana()

    if request.method == "POST":
        # Validación simple
        horas_str = (request.form.get("tiempo_pantalla") or "").strip()
        descansos_str = (request.form.get("descansos") or "").strip()

        try:
            tiempo_pantalla = float(horas_str.replace(",", "."))
            if tiempo_pantalla < 0:
                raise ValueError
        except ValueError:
            errores["tiempo_pantalla"] = "Ingresa un número válido de horas (ej: 4.5)."
            tiempo_pantalla = None

        try:
            descansos = int(descansos_str)
            if descansos < 0:
                raise ValueError
        except ValueError:
            errores["descansos"] = "Ingresa un entero válido (descansos ≥ 0)."
            descansos = None

        default_tiempo = horas_str
        default_descansos = descansos_str

        if not errores and tiempo_pantalla is not None and descansos is not None:
            datos = calcular_metricas(tiempo_pantalla, descansos)
            
            # Guardar en historial
            fecha_hoy = datetime.now().strftime("%Y-%m-%d")
            nuevo_registro = {
                "fecha": fecha_hoy,
                "tiempo_pantalla": tiempo_pantalla,
                "descansos": descansos,
                "indice_bienestar": datos["indice_bienestar"],
                "nivel_sobrecarga": datos["nivel_sobrecarga"],
                "timestamp": datetime.now().isoformat()
            }
            
            # Actualizar o agregar registro del día
            historial_actualizado = [h for h in historial if h.get("fecha") != fecha_hoy]
            historial_actualizado.insert(0, nuevo_registro)
            guardar_historial(historial_actualizado)
            historial = historial_actualizado
            datos_semana = obtener_datos_semana()

    return render_template(
        "index.html",
        datos=datos,
        errores=errores,
        default_tiempo=default_tiempo,
        default_descansos=default_descansos,
        historial=historial,
        datos_semana=datos_semana
    )

@app.route("/api/historial")
def api_historial():
    """Endpoint API para obtener el historial."""
    historial = cargar_historial()
    return jsonify(historial)

@app.template_filter("badge_class")
def badge_class(nivel):
    n = (nivel or "").lower()
    if "alta" in n:
        return "badge badge-danger"
    if "media" in n:
        return "badge badge-warning"
    return "badge badge-success"

@app.template_filter("gauge_width")
def gauge_width(pct):
    try:
        p = max(0, min(100, int(round(float(pct)))))
    except Exception:
        p = 0
    return f"{p}%"

@app.template_filter("formato_fecha")
def formato_fecha(fecha_str):
    """Formatea la fecha para mostrar 'Hoy', 'Ayer' o la fecha."""
    try:
        fecha = datetime.strptime(fecha_str, "%Y-%m-%d")
        hoy = datetime.now().date()
        
        if fecha.date() == hoy:
            return "Hoy"
        elif (hoy - fecha.date()).days == 1:
            return "Ayer"
        else:
            return fecha.strftime("%d/%m/%Y")
    except:
        return fecha_str

if __name__ == "__main__":
    app.run(debug=True)