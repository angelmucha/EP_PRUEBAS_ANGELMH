from sqlalchemy import create_engine, Column, Integer, String, Date, ForeignKey, DateTime
from sqlalchemy.orm import relationship, sessionmaker, declarative_base
from datetime import datetime, timedelta
from enum import Enum

import os
from dotenv import load_dotenv
load_dotenv()

Base = declarative_base()

DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL)
Session = sessionmaker(bind=engine)


class EstadoCopia(str, Enum):
    """Estados posibles de una copia de libro"""
    EN_BIBLIOTECA = "en_biblioteca"
    PRESTADA = "prestada"
    RESERVADA = "reservada"
    CON_RETRASO = "con_retraso"
    EN_REPARACION = "en_reparacion"


class Autor(Base):
    """Tabla de autores"""
    __tablename__ = 'autores'
    
    id_autor = Column(Integer, primary_key=True)
    nombre = Column(String(200), nullable=False)
    fecha_nacimiento = Column(Date, nullable=False)
    
    libros = relationship("Libro", back_populates="autor")
    
    def __repr__(self):
        return f"<Autor(id={self.id_autor}, nombre='{self.nombre}')>"


class Libro(Base):
    """Tabla de libros"""
    __tablename__ = 'libros'
    
    id_libro = Column(Integer, primary_key=True)
    nombre = Column(String(300), nullable=False)
    anio = Column(Integer, nullable=False)
    edicion = Column(String(100))
    id_autor = Column(Integer, ForeignKey('autores.id_autor'), nullable=False)
    
    autor = relationship("Autor", back_populates="libros")
    copias = relationship("Copia", back_populates="libro")
    suscripciones = relationship("Suscripcion", back_populates="libro")
    
    def tiene_copias_disponibles(self):
        """Verifica si hay copias disponibles"""
        return any(c.estado == EstadoCopia.EN_BIBLIOTECA.value for c in self.copias)
    
    def get_descripcion_completa(self):
        """Retorna descripción completa del libro"""
        desc = f"{self.nombre}"
        if self.edicion:
            desc += f" {self.edicion}"
        desc += f" - {self.autor.nombre}"
        return desc
    
    def __repr__(self):
        return f"<Libro(id={self.id_libro}, nombre='{self.nombre}', edicion='{self.edicion}')>"


class Copia(Base):
    """Tabla de copias físicas de libros"""
    __tablename__ = 'copias'
    
    id_copia = Column(Integer, primary_key=True)
    identificador = Column(String(50), nullable=False)
    estado = Column(String(50), nullable=False, default=EstadoCopia.EN_BIBLIOTECA.value)
    id_libro = Column(Integer, ForeignKey('libros.id_libro'), nullable=False)
    
    libro = relationship("Libro", back_populates="copias")
    prestamos = relationship("Prestamo", back_populates="copia")
    
    def __repr__(self):
        return f"<Copia(id={self.id_copia}, identificador='{self.identificador}', estado='{self.estado}')>"


class Lector(Base):
    """Tabla de lectores"""
    __tablename__ = 'lectores'
    
    id_lector = Column(Integer, primary_key=True)
    nombre = Column(String(200), nullable=False)
    email = Column(String(200), unique=True, nullable=False)
    dias_suspension = Column(Integer, default=0)
    fecha_fin_suspension = Column(DateTime, nullable=True)
    
    prestamos = relationship("Prestamo", back_populates="lector")
    suscripciones = relationship("Suscripcion", back_populates="lector")
    
    MAX_LIBROS_PRESTAMO = 3
    
    def puede_tomar_prestamo(self, fecha_actual: datetime) -> tuple[bool, str]:
        """Verifica si puede tomar un préstamo"""
        if self.esta_suspendido(fecha_actual):
            dias_restantes = (self.fecha_fin_suspension - fecha_actual).days
            return False, f"Estás suspendido por {dias_restantes} días más"
        
        prestamos_activos = [p for p in self.prestamos if p.fecha_devolucion_real is None]
        if len(prestamos_activos) >= self.MAX_LIBROS_PRESTAMO:
            return False, f"Ya tienes {self.MAX_LIBROS_PRESTAMO} libros en préstamo"
        
        return True, ""
    
    def esta_suspendido(self, fecha_actual: datetime) -> bool:
        """Verifica si está suspendido"""
        return self.fecha_fin_suspension and fecha_actual < self.fecha_fin_suspension
    
    def __repr__(self):
        return f"<Lector(id={self.id_lector}, nombre='{self.nombre}', email='{self.email}')>"


class Prestamo(Base):
    """Tabla de préstamos"""
    __tablename__ = 'prestamos'
    
    id_prestamo = Column(Integer, primary_key=True)
    id_copia = Column(Integer, ForeignKey('copias.id_copia'), nullable=False)
    id_lector = Column(Integer, ForeignKey('lectores.id_lector'), nullable=False)
    fecha_prestamo = Column(DateTime, nullable=False, default=datetime.now)
    fecha_devolucion_esperada = Column(DateTime, nullable=False)
    fecha_devolucion_real = Column(DateTime, nullable=True)
    dias_multa = Column(Integer, default=0)
    
    copia = relationship("Copia", back_populates="prestamos")
    lector = relationship("Lector", back_populates="prestamos")
    
    DIAS_PRESTAMO = 30
    DIAS_MULTA_POR_DIA_RETRASO = 2
    
    def calcular_dias_retraso(self, fecha_actual: datetime) -> int:
        """Calcula días de retraso"""
        fecha_ref = self.fecha_devolucion_real if self.fecha_devolucion_real else fecha_actual
        if fecha_ref > self.fecha_devolucion_esperada:
            return (fecha_ref - self.fecha_devolucion_esperada).days
        return 0
    
    def calcular_multa(self, fecha_actual: datetime) -> int:
        """Calcula días de multa"""
        return self.calcular_dias_retraso(fecha_actual) * self.DIAS_MULTA_POR_DIA_RETRASO
    
    def __repr__(self):
        return f"<Prestamo(id={self.id_prestamo}, lector='{self.lector.nombre}', fecha={self.fecha_prestamo})>"


class Suscripcion(Base):
    """Tabla de suscripciones BioAlert"""
    __tablename__ = 'suscripciones'
    
    id_suscripcion = Column(Integer, primary_key=True)
    id_lector = Column(Integer, ForeignKey('lectores.id_lector'), nullable=False)
    id_libro = Column(Integer, ForeignKey('libros.id_libro'), nullable=False)
    fecha_suscripcion = Column(DateTime, nullable=False, default=datetime.now)
    activa = Column(Integer, default=1)
    
    lector = relationship("Lector", back_populates="suscripciones")
    libro = relationship("Libro", back_populates="suscripciones")
    
    def __repr__(self):
        return f"<Suscripcion(id={self.id_suscripcion}, lector='{self.lector.nombre}', libro='{self.libro.nombre}')>"


def inicializar_base_datos():
    """Crea las tablas en la base de datos"""
    Base.metadata.create_all(engine)
    print("✅ Base de datos inicializada")


def cargar_datos_iniciales(session):
    """Carga datos de ejemplo"""
    if session.query(Autor).count() > 0:
        return
    
    somerville = Autor(
        nombre="Ian Somerville",
        fecha_nacimiento=datetime(1951, 2, 23).date()
    )
    session.add(somerville)
    session.commit()
    
    se_8th = Libro(nombre="Software Engineering", anio=2006, edicion="8th Edition", id_autor=somerville.id_autor)
    se_9th = Libro(nombre="Software Engineering", anio=2010, edicion="9th Edition", id_autor=somerville.id_autor)
    se_spanish = Libro(nombre="Software Engineering", anio=2011, edicion="Traducción Español", id_autor=somerville.id_autor)
    se_10th = Libro(nombre="Software Engineering", anio=2015, edicion="10th Edition", id_autor=somerville.id_autor)
    
    session.add_all([se_8th, se_9th, se_spanish, se_10th])
    session.commit()
    
    for i in range(1, 6):
        session.add(Copia(identificador=str(i), id_libro=se_8th.id_libro))
    
    for i in range(1, 6):
        session.add(Copia(identificador=str(i), id_libro=se_9th.id_libro))
    
    for i in range(1, 5):
        session.add(Copia(identificador=str(i), id_libro=se_spanish.id_libro))
    
    session.add(Copia(identificador="original", id_libro=se_10th.id_libro))
    session.commit()
    
    estudiante = Lector(nombre="Juan Pérez", email="juan.perez@universidad.edu")
    session.add(estudiante)
    session.commit()
    
    print("✅ Datos iniciales cargados")