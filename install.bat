@echo off
echo Installing AI Finance Assistant...
echo.

echo Installing Python dependencies...
pip install -r requirements.txt

echo.
echo Setting up environment...
echo Please set your GEMINI_API_KEY environment variable for AI features
echo You can get a free API key from: https://makersuite.google.com/app/apikey
echo.

echo Creating database...
python -c "from app import app, db; app.app_context().push(); db.create_all(); print('Database created successfully!')"

echo.
echo Installation complete!
echo.
echo To start the application, run: python app.py
echo Or use the start.bat file
echo.
pause
