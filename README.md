Для запуска проекта необходимо:
Клонировать репозиторий: git clone https://github.com/Otak1ch/3year_project.git
Создать и активировать виртуальное окружение: python -m venv .venv
.\.venv\Scripts\Activate.ps1
Установить зависимости: pip install -r requirements.txt
Создать бд и настроить бд: psql -U postgres -c "CREATE DATABASE realty_agency_db;"
psql -U postgres -d realty_agency_db -f init_db.sql
Настроить .env файл с данными о бд
запустить приложение: python main.py
