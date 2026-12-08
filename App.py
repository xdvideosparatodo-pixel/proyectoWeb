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
 
 
@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM usuario WHERE username = %s"
    cursor.execute(sql, (data['username'],))
    usuario = cursor.fetchone()
    cursor.close()
 
    if usuario is None:
        return jsonify({"error": "Datos incorrectos"}), 401
    if not check_password_hash(usuario['password_hash'], data['password']):
        return jsonify({"error": "Datos incorrectos"}), 401
 
    token = create_access_token(
        identity=str(usuario['id_usuario']),
        additional_claims={"rol": usuario['rol']})
    return jsonify(access_token=token, rol=usuario['rol'],
                   username=usuario['username'])
 
@app.route('/api/vehiculos', methods=['GET'])
@jwt_required()
def listar_vehiculos():
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM vehiculo")
    vehiculos = cursor.fetchall()
    cursor.close()
    return jsonify(vehiculos)
@app.route('/api/vehiculos', methods=['POST'])
@jwt_required()
def registrar_vehiculo():
    datos = request.get_json()
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM vehiculo WHERE placa = %s"
    cursor.execute(sql, (datos['placa'],))
    if cursor.fetchone() is not None:
        return jsonify({"error": "Esa placa ya existe"}), 400
    sql = """INSERT INTO vehiculo
             (placa, tipo, marca, modelo, ci_propietario)
             VALUES (%s, %s, %s, %s, %s)"""
    cursor.execute(sql, (datos['placa'], datos['tipo'], datos['marca'],
                         datos['modelo'], datos['ci_propietario']))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Vehiculo registrado"}), 201
@app.route('/api/espacios', methods=['GET'])
@jwt_required()
def listar_espacios():
    cursor = mysql.connection.cursor()
    cursor.execute("SELECT * FROM espacio")
    espacios = cursor.fetchall()
    cursor.close()
    return jsonify(espacios)
@app.route('/api/espacios/disponibles', methods=['GET'])
@jwt_required()
def espacios_disponibles():
    cursor = mysql.connection.cursor()
    sql = "SELECT * FROM espacio WHERE estado = 'DISPONIBLE'"
    cursor.execute(sql)
    espacios = cursor.fetchall()
    cursor.close()
    return jsonify(espacios)
@app.route('/api/espacios', methods=['POST'])
@jwt_required()
def registrar_espacio():
    if get_jwt()['rol'] != 'ADMIN':
        return jsonify({"error": "Solo el ADMIN puede hacerlo"}), 403
 
    datos = request.get_json()
    cursor = mysql.connection.cursor()
 
    sql = "SELECT * FROM espacio WHERE codigo = %s"
    cursor.execute(sql, (datos['codigo'],))
    if cursor.fetchone() is not None:
        return jsonify({"error": "Ese codigo ya existe"}), 400
 
    sql = """INSERT INTO espacio (codigo, zona, tipo, estado)
             VALUES (%s, %s, %s, %s)"""
    cursor.execute(sql, (datos['codigo'], datos['zona'],
                         datos['tipo'], datos['estado']))
    mysql.connection.commit()
    cursor.close()
    return jsonify({"mensaje": "Espacio registrado"}), 201
 
 
if __name__ == '__main__':
    app.run(debug=True)
 
