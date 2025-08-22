
import os
import sys
import subprocess
import webbrowser
import time
from pathlib import Path

def check_dependencies():
    try:
        import flask
        import flask_sqlalchemy
        import flask_login
        import pandas
        import numpy
        import yfinance
        import cv2
        import sklearn
        print("All required dependencies are installed!")
        return True
    except ImportError as e:
        print(f"Missing dependency: {e}")
        print("Please install dependencies using: pip install -r requirements.txt")
        return False

def check_tesseract():
    try:
        import pytesseract
        # Try to get tesseract version
        version = pytesseract.get_tesseract_version()
        print(f"Tesseract OCR is installed (version: {version})")
        return True
    except Exception as e:
        print("Tesseract OCR not found. Receipt processing will not work.")
        print("Install Tesseract from: https://github.com/UB-Mannheim/tesseract/wiki")
        return False

def create_directories():
    directories = ['uploads', 'static', 'static/js', 'templates']
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
    print("Directories created/verified")

def main():
    print("Starting AI Finance Assistant...")
    print("=" * 50)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Check Tesseract
    check_tesseract()
    
    # Create directories
    create_directories()
    
    print("\nStarting the application...")
    print("The application will open in your default browser")
    print("URL: http://localhost:5000")
    print("Press Ctrl+C to stop the application")
    print("=" * 50)
    
    # Start the Flask application
    try:
        # Import and run the app
        from app import app
        
        # Open browser after a short delay
        def open_browser():
            time.sleep(2)
            webbrowser.open('http://localhost:5000')
        
        import threading
        browser_thread = threading.Thread(target=open_browser)
        browser_thread.daemon = True
        browser_thread.start()
        
        # Run the Flask app
        app.run(debug=True, host='0.0.0.0', port=5000, use_reloader=False)
        
    except KeyboardInterrupt:
        print("\n Application stopped by user")
    except Exception as e:
        print(f" Error starting application: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
