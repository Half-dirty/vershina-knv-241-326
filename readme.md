# Вершина

Автоматизированная информационная система учёта восхождений альпинистского клуба. Кузнецов Никита Владимирович, группа 241-326.

## Функциональность

- Ведение справочников вершин и альпинистов.
- Регистрация групп, включение участников, фиксация времени окончания восхождения.
- Хронологическая история восхождений по вершине.
- Список участников за период, число завершённых восхождений каждого альпиниста на каждую вершину, число уникальных посетителей вершин.
- Авторизация, управление учётными записями, журнал отклонённых операций.

## Программное окружение

Ubuntu Desktop 24.04 LTS, Python 3.14.11, Django 5.2.20 LTS, PostgreSQL 18.7, Psycopg 3.3.10, Gunicorn 27.0.1, WhiteNoise 6.12.0.

## Запуск

Требуется PostgreSQL с базой `vershina` и ролью `vershina`, владеющей базой.

```bash
sudo -u postgres createuser --pwprompt vershina
sudo -u postgres createdb -O vershina vershina
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

В `.env` задаются `DJANGO_SECRET_KEY` (не менее 32 символов), `POSTGRES_PASSWORD` и адрес ВМ в `DJANGO_ALLOWED_HOSTS`. Случайный ключ формируется командой `python -c 'import secrets; print(secrets.token_urlsafe(48))'`.

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py collectstatic --noinput
gunicorn config.wsgi:application --bind 0.0.0.0:8000
```

Приложение доступно на порту 8000. Учётные записи сотрудников создаются через `/admin/`; для сотрудников не устанавливается признак доступа к административному разделу.

Лицензия MIT.
