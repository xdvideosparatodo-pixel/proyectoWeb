import os
import math
from datetime import datetime, timedelta
from dotenv import load_dotenv
from flask import Flask, request, jsonify, render_template
from flask_mysqldb import MySQL
from flask_jwt_extended import JWTManager, create_access_token
from flask_jwt_extended import jwt_required, get_jwt
from werkzeug.security import check_password_hash

load_dotenv(override=True)

app = Flask(__name__)

app.config['MYSQL_HOST'] = os.environ['DB_HOST']
app.config['MYSQL_USER'] = os.environ['DB_USER']
app.config['MYSQL_PASSWORD'] = os.environ['DB_PASSWORD']
app.config['MYSQL_DB'] = os.environ['DB_NAME']
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'
app.config['JWT_SECRET_KEY'] = os.environ['JWT_SECRET']
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=8)

mysql = MySQL(app)
jwt = JWTManager(app)


# ==================== VISTAS HTML ====================

@app.route('/')
def inicio():
    return render_template('index.html')

@app.route('/login')
def vista_login():
    return render_template('templates_divididos/templates/login.html')

@app.route('/registros')
def vista_registros():
    return render_template('templates_divididos/templates/registros.html')

@app.route('/vehiculos')
def vista_vehiculos():
    return render_template('templates_divididos/templates/vehiculos.html')

@app.route('/espacios')
def vista_espacios():
    return render_template('templates_divididos/templates/espacios.html')

@app.route('/tarifas')
def vista_tarifas():
    return render_template('templates_divididos/templates/tarifas.html')

@app.route('/reportes')
def vista_reportes():
    return render_template('templates_divididos/templates/reportes.html')

# ==================== API REST ====================

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get('username')
    password = data.get('password')
    if not username or not password:
        return jsonify({"error": "Faltan credenciales"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM usuario WHERE username = %s"
        cursor.execute(sql, (username,))
        usuario = cursor.fetchone()
    finally:
        cursor.close()

    if usuario is None:
        return jsonify({"error": "Datos incorrectos"}), 401
    if not check_password_hash(usuario['password_hash'], password):
        return jsonify({"error": "Datos incorrectos"}), 401

    token = create_access_token(
        identity=str(usuario['id_usuario']),
        additional_claims={"rol": usuario['rol']}
    )
    return jsonify(
        access_token=token,
        rol=usuario['rol'],
        username=usuario['username']
    )


@app.route('/api/vehiculos', methods=['GET'])
@jwt_required()
def listar_vehiculos():
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT * FROM vehiculo")
        vehiculos = cursor.fetchall()
    finally:
        cursor.close()
    return jsonify(vehiculos)


@app.route('/api/vehiculos', methods=['POST'])
@jwt_required()
def registrar_vehiculo():
    datos = request.get_json(silent=True) or {}
    campos = ('placa', 'tipo', 'marca', 'modelo', 'ci_propietario')
    if not all(datos.get(c) for c in campos):
        return jsonify({"error": "Faltan datos obligatorios del vehiculo"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM vehiculo WHERE placa = %s"
        cursor.execute(sql, (datos['placa'],))
        if cursor.fetchone() is not None:
            return jsonify({"error": "Esa placa ya existe"}), 400

        sql = """INSERT INTO vehiculo
                 (placa, tipo, marca, modelo, ci_propietario)
                 VALUES (%s, %s, %s, %s, %s)"""
        cursor.execute(sql, (
            datos['placa'], datos['tipo'], datos['marca'],
            datos['modelo'], datos['ci_propietario']
        ))
        mysql.connection.commit()
    finally:
        cursor.close()
    return jsonify({"mensaje": "Vehiculo registrado"}), 201


@app.route('/api/espacios', methods=['GET'])
@jwt_required()
def listar_espacios():
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT * FROM espacio")
        espacios = cursor.fetchall()
    finally:
        cursor.close()
    return jsonify(espacios)


@app.route('/api/espacios/disponibles', methods=['GET'])
@jwt_required()
def espacios_disponibles():
    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM espacio WHERE estado = 'DISPONIBLE'"
        cursor.execute(sql)
        espacios = cursor.fetchall()
    finally:
        cursor.close()
    return jsonify(espacios)


@app.route('/api/espacios', methods=['POST'])
@jwt_required()
def registrar_espacio():
    if get_jwt()['rol'] != 'ADMIN':
        return jsonify({"error": "Solo el ADMIN puede hacerlo"}), 403

    datos = request.get_json(silent=True) or {}
    campos = ('codigo', 'zona', 'tipo', 'estado')
    if not all(datos.get(c) for c in campos):
        return jsonify({"error": "Faltan datos obligatorios del espacio"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM espacio WHERE codigo = %s"
        cursor.execute(sql, (datos['codigo'],))
        if cursor.fetchone() is not None:
            return jsonify({"error": "Ese codigo ya existe"}), 400

        sql = """INSERT INTO espacio (codigo, zona, tipo, estado)
                 VALUES (%s, %s, %s, %s)"""
        cursor.execute(sql, (
            datos['codigo'], datos['zona'],
            datos['tipo'], datos['estado']
        ))
        mysql.connection.commit()
    finally:
        cursor.close()
    return jsonify({"mensaje": "Espacio registrado"}), 201


@app.route('/api/tarifas', methods=['GET'])
@jwt_required()
def listar_tarifas():
    cursor = mysql.connection.cursor()
    try:
        cursor.execute("SELECT * FROM tarifa")
        tarifas = cursor.fetchall()
    finally:
        cursor.close()
    return jsonify(tarifas)


@app.route('/api/tarifas', methods=['POST'])
@jwt_required()
def registrar_tarifa():
    if get_jwt()['rol'] != 'ADMIN':
        return jsonify({"error": "Solo el ADMIN puede hacerlo"}), 403

    datos = request.get_json(silent=True) or {}
    if not datos.get('tipo') or datos.get('precio_hora') is None or not datos.get('estado'):
        return jsonify({"error": "Faltan datos obligatorios de la tarifa"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = """INSERT INTO tarifa
                 (tipo, precio_hora, precio_dia_max, estado)
                 VALUES (%s, %s, %s, %s)"""
        cursor.execute(sql, (
            datos['tipo'], datos['precio_hora'],
            datos.get('precio_dia_max'), datos['estado']
        ))
        mysql.connection.commit()
    finally:
        cursor.close()
    return jsonify({"mensaje": "Tarifa registrada"}), 201


@app.route('/api/registros/ingreso', methods=['POST'])
@jwt_required()
def registrar_ingreso():
    datos = request.get_json(silent=True) or {}
    id_vehiculo = datos.get('id_vehiculo')
    if not id_vehiculo:
        return jsonify({"error": "Falta id_vehiculo"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM vehiculo WHERE id_vehiculo = %s"
        cursor.execute(sql, (id_vehiculo,))
        vehiculo = cursor.fetchone()
        if vehiculo is None:
            return jsonify({"error": "Vehiculo no encontrado"}), 404

        sql = """SELECT * FROM registro
                 WHERE id_vehiculo = %s AND estado = 'ACTIVO'"""
        cursor.execute(sql, (id_vehiculo,))
        if cursor.fetchone() is not None:
            return jsonify({"error": "El vehiculo ya esta dentro"}), 409

        sql = """SELECT * FROM tarifa
                 WHERE tipo = %s AND estado = 'VIGENTE' LIMIT 1"""
        cursor.execute(sql, (vehiculo['tipo'],))
        tarifa = cursor.fetchone()
        if tarifa is None:
            return jsonify({"error": "No hay tarifa vigente"}), 409

        sql = """SELECT * FROM espacio
                 WHERE tipo = %s AND estado = 'DISPONIBLE' LIMIT 1"""
        cursor.execute(sql, (vehiculo['tipo'],))
        espacio = cursor.fetchone()
        if espacio is None:
            return jsonify({"error": "No hay espacios disponibles"}), 409

        sql = """INSERT INTO registro
                 (id_vehiculo, id_espacio, id_tarifa, fecha_ingreso, estado)
                 VALUES (%s, %s, %s, %s, 'ACTIVO')"""
        cursor.execute(sql, (
            id_vehiculo, espacio['id_espacio'],
            tarifa['id_tarifa'], datetime.now()
        ))
        sql = "UPDATE espacio SET estado = 'OCUPADO' WHERE id_espacio = %s"
        cursor.execute(sql, (espacio['id_espacio'],))
        mysql.connection.commit()
    finally:
        cursor.close()

    return jsonify({
        "mensaje": "Ingreso registrado. Espacio: " + espacio['codigo']
    }), 201


@app.route('/api/registros/activos', methods=['GET'])
@jwt_required()
def registros_activos():
    cursor = mysql.connection.cursor()
    try:
        sql = """SELECT r.id_registro, r.fecha_ingreso, v.placa, v.tipo,
                        e.codigo AS espacio
                 FROM registro r
                 INNER JOIN vehiculo v ON v.id_vehiculo = r.id_vehiculo
                 INNER JOIN espacio e ON e.id_espacio = r.id_espacio
                 WHERE r.estado = 'ACTIVO'"""
        cursor.execute(sql)
        activos = cursor.fetchall()
    finally:
        cursor.close()

    for fila in activos:
        fila['fecha_ingreso'] = str(fila['fecha_ingreso'])
    return jsonify(activos)


@app.route('/api/registros/<int:id>/salida', methods=['PATCH'])
@jwt_required()
def registrar_salida(id):
    cursor = mysql.connection.cursor()
    try:
        sql = "SELECT * FROM registro WHERE id_registro = %s"
        cursor.execute(sql, (id,))
        registro = cursor.fetchone()
        if registro is None:
            return jsonify({"error": "Registro no encontrado"}), 404
        if registro['estado'] != 'ACTIVO':
            return jsonify({"error": "Este vehiculo ya salio"}), 409

        sql = "SELECT * FROM tarifa WHERE id_tarifa = %s"
        cursor.execute(sql, (registro['id_tarifa'],))
        tarifa = cursor.fetchone()
        ahora = datetime.now()
        segundos = (ahora - registro['fecha_ingreso']).total_seconds()
        horas = math.ceil(segundos / 3600)
        if horas < 1:
            horas = 1
        precio = float(tarifa['precio_hora'])
        importe = horas * precio
        if tarifa['precio_dia_max'] is not None:
            tope = float(tarifa['precio_dia_max'])
            dias = horas // 24
            resto = horas % 24
            importe = dias * tope + min(resto * precio, tope)

        sql = """UPDATE registro SET fecha_salida = %s, horas_cobradas = %s,
                 importe_total = %s, estado = 'FINALIZADO'
                 WHERE id_registro = %s"""
        cursor.execute(sql, (ahora, horas, importe, id))
        sql = "UPDATE espacio SET estado = 'DISPONIBLE' WHERE id_espacio = %s"
        cursor.execute(sql, (registro['id_espacio'],))
        mysql.connection.commit()
    finally:
        cursor.close()

    return jsonify({
        "mensaje": "Salida registrada",
        "horas": horas,
        "importe": importe
    })


@app.route('/api/reportes', methods=['GET'])
@jwt_required()
def reporte():
    if get_jwt()['rol'] != 'ADMIN':
        return jsonify({"error": "Solo el ADMIN puede hacerlo"}), 403

    desde = request.args.get('desde')
    hasta = request.args.get('hasta')
    if not desde or not hasta:
        return jsonify({"error": "Debes indicar las fechas desde y hasta"}), 400

    cursor = mysql.connection.cursor()
    try:
        sql = """SELECT DATE(fecha_salida) AS fecha,
                        COUNT(*) AS vehiculos,
                        SUM(importe_total) AS total
                 FROM registro
                 WHERE estado = 'FINALIZADO'
                 AND DATE(fecha_salida) BETWEEN %s AND %s
                 GROUP BY DATE(fecha_salida)"""
        cursor.execute(sql, (desde, hasta))
        filas = cursor.fetchall()
    finally:
        cursor.close()

    for fila in filas:
        fila['fecha'] = str(fila['fecha'])
        fila['total'] = float(fila['total'] or 0)
    return jsonify(filas)


if __name__ == '__main__':
    app.run(debug=True)
