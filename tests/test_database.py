from src.app.database import get_db


def test_database_isolation(app):
    with app.app_context():
        db = get_db()
        cursor = db.cursor()

        try:
            cursor.execute("SELECT DATABASE()")
            database_name = cursor.fetchone()[0]

            assert database_name == "academic_planner_test"

        finally:
            cursor.close()


def test_database_connection(app):
    with app.app_context():
        db = get_db()

        assert db.is_connected()