@echo off
echo Starting VideoChat Application...

echo.
echo Starting Redis server...
start "Redis" redis-server

echo.
echo Starting Django backend (ASGI)...
cd backend
rem Always run Django backend from the backend directory and set DJANGO_SETTINGS_MODULE safely
cd backend
start "Django Backend" cmd /k "venv\Scripts\activate && set \"DJANGO_SETTINGS_MODULE=videochat.settings\" && daphne -b 0.0.0.0 -p 8000 videochat.asgi:application"

echo.
echo Starting React frontend...
cd ..\frontend
start "React Frontend" cmd /k "npm start"

echo.
echo All services are starting...
echo Backend: http://localhost:8000
echo Frontend: http://localhost:3000
echo Admin: http://localhost:8000/admin (admin/admin123)
echo.
pause
