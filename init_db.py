"""
init_db.py
Script para inicializar la base de datos y cargar datos iniciales
Ejecutar solo una vez: python init_db.py
"""

from modelos import Session, inicializar_base_datos, cargar_datos_iniciales


def main():
    """Inicializa la base de datos y carga datos iniciales"""
    print("=" * 60)
    print("INICIALIZACIÓN DE BASE DE DATOS")
    print("=" * 60)
    
    try:
        # Crear tablas
        print("\n🔧 Creando estructura de base de datos...")
        inicializar_base_datos()
        
        # Cargar datos iniciales
        print("\n📚 Cargando datos iniciales...")
        session = Session()
        cargar_datos_iniciales(session)
        session.close()
        
        print("\n" + "=" * 60)
        print("✅ Inicialización completada exitosamente")
        print("=" * 60)
        print("\nAhora puedes ejecutar: python sistema.py")
        
    except Exception as e:
        print(f"\n❌ Error durante la inicialización: {e}")
        print("\nVerifica que:")
        print("  1. PostgreSQL esté ejecutándose en el puerto 5433")
        print("  2. La base de datos 'biblioteca_db' esté creada")
        print("  3. Las credenciales sean correctas")


if __name__ == "__main__":
    main()