"""
sistema.py
Lógica de negocio y aplicación principal del sistema de biblioteca
"""

from datetime import datetime, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session as SessionType
from modelos import (
    Session, Libro, Autor, Copia, Lector, Prestamo, Suscripcion,
    EstadoCopia, inicializar_base_datos, cargar_datos_iniciales
)


class BioAlert:
    """Sistema de notificación (Singleton)"""
    _instancia = None
    
    def __new__(cls):
        if cls._instancia is None:
            cls._instancia = super().__new__(cls)
        return cls._instancia
    
    @staticmethod
    def suscribir(session: SessionType, lector: Lector, libro: Libro) -> None:
        """Suscribe un lector a un libro"""
        suscripcion_existente = session.query(Suscripcion).filter_by(
            id_lector=lector.id_lector,
            id_libro=libro.id_libro,
            activa=1
        ).first()
        
        if not suscripcion_existente:
            suscripcion = Suscripcion(
                id_lector=lector.id_lector,
                id_libro=libro.id_libro
            )
            session.add(suscripcion)
            session.commit()
    
    @staticmethod
    def notificar_disponibilidad(session: SessionType, libro: Libro) -> List[str]:
        """Notifica a los suscriptores"""
        suscripciones = session.query(Suscripcion).filter_by(
            id_libro=libro.id_libro,
            activa=1
        ).all()
        
        mensajes = []
        for suscripcion in suscripciones:
            mensaje = f"📧 Email enviado a {suscripcion.lector.email}: El libro '{libro.get_descripcion_completa()}' está disponible"
            mensajes.append(mensaje)
        
        return mensajes


class BibliotecaService:
    """Servicio de lógica de negocio de la biblioteca"""
    
    def __init__(self, session: SessionType):
        self.session = session
        self.bio_alert = BioAlert()
    
    def buscar_libros_por_autor(self, nombre_autor: str) -> List[Libro]:
        """Busca libros por nombre de autor"""
        return self.session.query(Libro).join(Autor).filter(
            Autor.nombre.ilike(f"%{nombre_autor}%")
        ).all()
    
    def contar_copias_por_autor(self, nombre_autor: str) -> int:
        """Cuenta copias de libros de un autor"""
        libros = self.buscar_libros_por_autor(nombre_autor)
        return sum(len(libro.copias) for libro in libros)
    
    def listar_copias_por_autor(self, nombre_autor: str) -> List[str]:
        """Lista todas las copias de un autor"""
        libros = self.buscar_libros_por_autor(nombre_autor)
        copias_desc = []
        
        for libro in libros:
            for copia in libro.copias:
                desc = f"{libro.nombre}"
                if libro.edicion:
                    desc += f" {libro.edicion}"
                desc += f" copia {copia.identificador}"
                copias_desc.append(desc)
        
        return copias_desc
    
    def buscar_libro_especifico(self, nombre: str, edicion: Optional[str] = None,
                                autor: Optional[str] = None) -> Optional[Libro]:
        """Busca un libro específico"""
        query = self.session.query(Libro).join(Autor)
        query = query.filter(Libro.nombre.ilike(f"%{nombre}%"))
        
        if edicion:
            query = query.filter(Libro.edicion.ilike(f"%{edicion}%"))
        if autor:
            query = query.filter(Autor.nombre.ilike(f"%{autor}%"))
        
        return query.first()
    
    def prestar_libro(self, lector: Lector, libro: Libro) -> tuple[bool, str]:
        """Procesa préstamo de un libro"""
        fecha_actual = datetime.now()
        puede_prestar, mensaje = lector.puede_tomar_prestamo(fecha_actual)
        
        if not puede_prestar:
            return False, mensaje
        
        copia_disponible = next(
            (c for c in libro.copias if c.estado == EstadoCopia.EN_BIBLIOTECA.value),
            None
        )
        
        if copia_disponible:
            fecha_devolucion = fecha_actual + timedelta(days=Prestamo.DIAS_PRESTAMO)
            prestamo = Prestamo(
                id_copia=copia_disponible.id_copia,
                id_lector=lector.id_lector,
                fecha_prestamo=fecha_actual,
                fecha_devolucion_esperada=fecha_devolucion
            )
            
            copia_disponible.estado = EstadoCopia.PRESTADA.value
            
            self.session.add(prestamo)
            self.session.commit()
            
            return True, f"Préstamo realizado. Devolver antes del {fecha_devolucion.date()}"
        
        return False, "No hay copias disponibles"
    
    def devolver_libro(self, lector: Lector, copia: Copia) -> str:
        """Procesa devolución de un libro"""
        fecha_actual = datetime.now()
        
        prestamo = self.session.query(Prestamo).filter_by(
            id_copia=copia.id_copia,
            id_lector=lector.id_lector,
            fecha_devolucion_real=None
        ).first()
        
        if not prestamo:
            return "No se encontró el préstamo activo"
        
        prestamo.fecha_devolucion_real = fecha_actual
        multa = prestamo.calcular_multa(fecha_actual)
        prestamo.dias_multa = multa
        
        if multa > 0:
            copia.estado = EstadoCopia.EN_BIBLIOTECA.value
            lector.dias_suspension += multa
            
            if lector.fecha_fin_suspension and lector.fecha_fin_suspension > fecha_actual:
                lector.fecha_fin_suspension += timedelta(days=multa)
            else:
                lector.fecha_fin_suspension = fecha_actual + timedelta(days=multa)
        else:
            copia.estado = EstadoCopia.EN_BIBLIOTECA.value
        
        self.session.commit()
        
        mensajes_notif = self.bio_alert.notificar_disponibilidad(self.session, copia.libro)
        
        mensaje = "Libro devuelto exitosamente"
        if lector.esta_suspendido(fecha_actual):
            dias = (lector.fecha_fin_suspension - fecha_actual).days
            mensaje += f". Suspensión de {dias} días por retraso"
        
        if mensajes_notif:
            mensaje += "\n" + "\n".join(mensajes_notif)
        
        return mensaje
    
    def suscribir_a_libro(self, lector: Lector, libro: Libro) -> str:
        """Suscribe a un lector a un libro"""
        self.bio_alert.suscribir(self.session, lector, libro)
        return f"Suscripción exitosa. Recibirás un email a {lector.email} cuando '{libro.get_descripcion_completa()}' esté disponible"


def menu_principal():
    """Menú principal del sistema"""
    print("=" * 60)
    print("SISTEMA DE GESTIÓN DE BIBLIOTECA")
    print("=" * 60)
    
    try:
        session = Session()
        
        biblioteca = BibliotecaService(session)
        estudiante = session.query(Lector).filter_by(email="juan.perez@universidad.edu").first()
        
        while True:
            print("\n" + "=" * 60)
            print("MENÚ PRINCIPAL")
            print("=" * 60)
            print("1. Buscar libros por autor")
            print("2. Solicitar préstamo")
            print("3. Devolver libro")
            print("4. Ver mis préstamos activos")
            print("5. Suscribirse a un libro")
            print("6. Ver todos los libros")
            print("7. Salir")
            
            opcion = input("\nSeleccione una opción: ").strip()
            
            if opcion == "1":
                autor = input("Nombre del autor: ").strip()
                libros = biblioteca.buscar_libros_por_autor(autor)
                print(f"\n📚 Encontrados {len(libros)} libros:")
                for libro in libros:
                    copias_disp = sum(1 for c in libro.copias if c.estado == EstadoCopia.EN_BIBLIOTECA.value)
                    print(f"  - {libro.get_descripcion_completa()} ({copias_disp} copias disponibles)")
            
            elif opcion == "2":
                nombre_libro = input("Nombre del libro: ").strip()
                edicion = input("Edición (Enter para omitir): ").strip() or None
                libro = biblioteca.buscar_libro_especifico(nombre_libro, edicion)
                
                if libro:
                    exito, mensaje = biblioteca.prestar_libro(estudiante, libro)
                    print(f"\n{'✅' if exito else '❌'} {mensaje}")
                else:
                    print("\n❌ Libro no encontrado")
            
            elif opcion == "3":
                prestamos_activos = [p for p in estudiante.prestamos if p.fecha_devolucion_real is None]
                
                if not prestamos_activos:
                    print("\n❌ No tienes préstamos activos")
                else:
                    print("\n📚 Tus préstamos activos:")
                    for i, prestamo in enumerate(prestamos_activos, 1):
                        print(f"  {i}. {prestamo.copia.libro.get_descripcion_completa()} - copia {prestamo.copia.identificador}")
                    
                    try:
                        idx = int(input("\nNúmero de préstamo a devolver: ")) - 1
                        if 0 <= idx < len(prestamos_activos):
                            copia = prestamos_activos[idx].copia
                            mensaje = biblioteca.devolver_libro(estudiante, copia)
                            print(f"\n✅ {mensaje}")
                        else:
                            print("\n❌ Número inválido")
                    except ValueError:
                        print("\n❌ Entrada inválida")
            
            elif opcion == "4":
                prestamos_activos = [p for p in estudiante.prestamos if p.fecha_devolucion_real is None]
                
                if not prestamos_activos:
                    print("\n📚 No tienes préstamos activos")
                else:
                    print("\n📚 Tus préstamos activos:")
                    for prestamo in prestamos_activos:
                        dias_rest = (prestamo.fecha_devolucion_esperada - datetime.now()).days
                        print(f"  - {prestamo.copia.libro.get_descripcion_completa()}")
                        print(f"    Vence en {dias_rest} días ({prestamo.fecha_devolucion_esperada.date()})")
            
            elif opcion == "5":
                nombre_libro = input("Nombre del libro: ").strip()
                libro = biblioteca.buscar_libro_especifico(nombre_libro)
                
                if libro:
                    mensaje = biblioteca.suscribir_a_libro(estudiante, libro)
                    print(f"\n✅ {mensaje}")
                else:
                    print("\n❌ Libro no encontrado")
            
            elif opcion == "6":
                libros = session.query(Libro).all()
                print(f"\n📚 Catálogo completo ({len(libros)} libros):")
                for libro in libros:
                    copias_disp = sum(1 for c in libro.copias if c.estado == EstadoCopia.EN_BIBLIOTECA.value)
                    print(f"  - {libro.get_descripcion_completa()}")
                    print(f"    {len(libro.copias)} copias totales, {copias_disp} disponibles")
            
            elif opcion == "7":
                print("\n👋 ¡Hasta luego!")
                session.close()
                break
            
            else:
                print("\n❌ Opción inválida")
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        print("Verifica que PostgreSQL esté ejecutándose y la base de datos esté creada")


if __name__ == "__main__":
    menu_principal()