"""Django settings of the generator: only the problem bank's tables. It doesn't get the web services'
secrets (JWT_SECRET), because it doesn't need them."""
from config import env

DATABASES = {"default": env.database(env.text("DATABASE_URL"))}
INSTALLED_APPS = ["problems"]
USE_TZ = True
TIME_ZONE = "UTC"
