from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
from sqlalchemy import func

app = Flask(__name__)

# ============================================
# CONFIGURACIÓN
# ============================================

# Clave secreta para sesiones
app.secret_key = 'tu_clave_secreta_super_segura_cambiame'

# Configuración de MySQL
# Formato: mysql+pymysql://usuario:contraseña@host:puerto/nombre_base_datos
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost:3306/bienestar_digital'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ECHO'] = False  # Cambiar a True para ver las consultas SQL

# Inicializar SQLAlchemy
db = SQLAlchemy(app)

# Configuración de Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Por favor inicia sesión para acceder.'
login_manager.login_message_category = 'info'

# ============================================
# MODELOS DE BASE DE DATOS
# ============================================

class Usuario(UserMixin, db.Model):
    __tablename__ = 'usuarios'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    fecha_registro = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relación con historial
    historial = db.relationship('Historial', backref='usuario', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Encripta y guarda la contraseña"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Verifica la contraseña"""
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<Usuario {self.username}>'


class Historial(db.Model):
    __tablename__ = 'historial'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('usuarios.id'), nullable=False, index=True)
    fecha = db.Column(db.Date, nullable=False, index=True)
    tiempo_pantalla = db.Column(db.Float, nullable=False)
    descansos = db.Column(db.Integer, nullable=False)
    indice_bienestar = db.Column(db.Integer, nullable=False)
    nivel_sobrecarga = db.Column(db.String(20), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Constraint único para evitar duplicados (un registro por usuario por día)
    __table_args__ = (
        db.UniqueConstraint('user_id', 'fecha', name='unique_user_fecha'),
    )
    
    def __repr__(self):
        return f'<Historial {self.fecha} - Usuario {self.user_id}>'


# ============================================
# FLASK-LOGIN
# ============================================

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))


# ============================================
# FUNCIONES DE HISTORIAL
# ============================================

def obtener_datos_semana(user_id):
    """Obtiene los datos de los últimos 7 días para el gráfico"""
    hoy = datetime.now().date()
    datos_semana = []
    
    for i in range(6, -1, -1):
        fecha = hoy - timedelta(days=i)
        
        # Buscar datos del día en la base de datos
        registro = Historial.query.filter_by(
            user_id=user_id, 
            fecha=fecha
        ).first()
        
        datos_semana.append({
            "fecha": fecha.strftime("%Y-%m-%d"),
            "dia_corto": fecha.strftime("%a"),
            "tiempo_pantalla": registro.tiempo_pantalla if registro else 0,
            "indice_bienestar": registro.indice_bienestar if registro else 0,
            "descansos": registro.descansos if registro else 0
        })
    
    return datos_semana


def calcular_metricas(tiempo_pantalla: float, descansos: int):
    """Calcula las métricas de bienestar digital"""
    nivel_sobrecarga = "Baja"
    recomendacion = "¡Excelente! Mantén tus hábitos saludables."
    bienestar_calculado = 100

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

    if tiempo_pantalla >= 0.3:
        recomendacion += " 💡 Recuerda: cada 20 minutos aplica la regla 20-20-20."

    bienestar_calculado += descansos * 5
    indice_bienestar = max(0, min(100, bienestar_calculado))

    return {
        "tiempo_pantalla": tiempo_pantalla,
        "descansos": descansos,
        "indice_bienestar": indice_bienestar,
        "nivel_sobrecarga": nivel_sobrecarga,
        "recomendacion": recomendacion
    }


# ============================================
# RUTAS DE AUTENTICACIÓN
# ============================================

@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()
        
        # Validaciones
        errores = {}
        
        if not username or len(username) < 3:
            errores["username"] = "El usuario debe tener al menos 3 caracteres."
        
        if not email or "@" not in email:
            errores["email"] = "Ingresa un email válido."
        
        if not password or len(password) < 6:
            errores["password"] = "La contraseña debe tener al menos 6 caracteres."
        
        if password != confirm_password:
            errores["confirm_password"] = "Las contraseñas no coinciden."
        
        if not errores:
            # Verificar si el usuario ya existe
            existing_user = Usuario.query.filter(
                (Usuario.username == username) | (Usuario.email == email)
            ).first()
            
            if existing_user:
                if existing_user.username == username:
                    errores["username"] = "Este usuario ya está registrado."
                if existing_user.email == email:
                    errores["email"] = "Este email ya está registrado."
            else:
                # Crear nuevo usuario
                nuevo_usuario = Usuario(username=username, email=email)
                nuevo_usuario.set_password(password)
                
                try:
                    db.session.add(nuevo_usuario)
                    db.session.commit()
                    flash('¡Registro exitoso! Ahora puedes iniciar sesión.', 'success')
                    return redirect(url_for('login'))
                except Exception as e:
                    db.session.rollback()
                    errores["general"] = "Error al crear la cuenta. Intenta nuevamente."
                    print(f"Error en registro: {e}")
        
        return render_template('register.html', errores=errores, username=username, email=email)
    
    return render_template('register.html', errores={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        errores = {}
        
        if not username:
            errores["username"] = "Ingresa tu usuario."
        
        if not password:
            errores["password"] = "Ingresa tu contraseña."
        
        if not errores:
            user = Usuario.query.filter_by(username=username).first()
            
            if user and user.check_password(password):
                login_user(user, remember=True)
                
                next_page = request.args.get('next')
                return redirect(next_page if next_page else url_for('index'))
            else:
                errores["general"] = "Usuario o contraseña incorrectos."
        
        return render_template('login.html', errores=errores, username=username)
    
    return render_template('login.html', errores={})


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash('Has cerrado sesión correctamente.', 'info')
    return redirect(url_for('login'))


# ============================================
# RUTA PRINCIPAL (PROTEGIDA)
# ============================================

@app.route("/", methods=["GET", "POST"])
@login_required
def index():
    datos = None
    errores = {}
    default_tiempo = ""
    default_descansos = "2"
    
    # Cargar historial del usuario actual
    historial = Historial.query.filter_by(user_id=current_user.id).order_by(Historial.fecha.desc()).all()
    datos_semana = obtener_datos_semana(current_user.id)

    if request.method == "POST":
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
            
            # Guardar o actualizar en la base de datos
            fecha_hoy = datetime.now().date()
            
            # Buscar si ya existe un registro para hoy
            registro_existente = Historial.query.filter_by(
                user_id=current_user.id,
                fecha=fecha_hoy
            ).first()
            
            if registro_existente:
                # Actualizar registro existente
                registro_existente.tiempo_pantalla = tiempo_pantalla
                registro_existente.descansos = descansos
                registro_existente.indice_bienestar = datos["indice_bienestar"]
                registro_existente.nivel_sobrecarga = datos["nivel_sobrecarga"]
                registro_existente.timestamp = datetime.utcnow()
            else:
                # Crear nuevo registro
                nuevo_registro = Historial(
                    user_id=current_user.id,
                    fecha=fecha_hoy,
                    tiempo_pantalla=tiempo_pantalla,
                    descansos=descansos,
                    indice_bienestar=datos["indice_bienestar"],
                    nivel_sobrecarga=datos["nivel_sobrecarga"]
                )
                db.session.add(nuevo_registro)
            
            try:
                db.session.commit()
                # Recargar datos
                historial = Historial.query.filter_by(user_id=current_user.id).order_by(Historial.fecha.desc()).all()
                datos_semana = obtener_datos_semana(current_user.id)
            except Exception as e:
                db.session.rollback()
                errores["general"] = "Error al guardar los datos."
                print(f"Error guardando: {e}")

    return render_template(
        "index.html",
        datos=datos,
        errores=errores,
        default_tiempo=default_tiempo,
        default_descansos=default_descansos,
        historial=historial,
        datos_semana=datos_semana,
        usuario=current_user.username
    )


# ============================================
# FILTROS DE TEMPLATE
# ============================================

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
def formato_fecha(fecha_obj):
    try:
        # Si es un objeto date de Python
        if isinstance(fecha_obj, datetime):
            fecha = fecha_obj.date()
        elif isinstance(fecha_obj, str):
            fecha = datetime.strptime(fecha_obj, "%Y-%m-%d").date()
        else:
            fecha = fecha_obj
        
        hoy = datetime.now().date()
        
        if fecha == hoy:
            return "Hoy"
        elif (hoy - fecha).days == 1:
            return "Ayer"
        else:
            return fecha.strftime("%d/%m/%Y")
    except:
        return str(fecha_obj)


# ============================================
# INICIALIZACIÓN
# ============================================

def init_db():
    """Crea las tablas en la base de datos"""
    with app.app_context():
        db.create_all()
        print("✅ Base de datos inicializada correctamente")


if __name__ == "__main__":
    # Crear tablas si no existen
    init_db()
    
    # Ejecutar aplicación
    app.run(debug=True)