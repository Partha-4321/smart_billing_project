# Smart Billing & Discount Calculator – Website

A web-based billing application for small shops and academic demonstration. It uses Flask for the backend and HTML, CSS, and JavaScript for the browser interface.

## Features
- Add, edit, and remove bill items
- Calculate line totals and subtotal
- Percentage or fixed discounts
- Optional minimum-spend condition and maximum discount cap
- Cashback calculation
- Live billing summary
- Receipt printing through the browser
- TXT and CSV receipt downloads
- Input validation

## Requirements
- Python 3.9 or newer
- Flask (installed from `requirements.txt`)
- A modern browser

## Run locally
1. Extract the project ZIP and open the project directory in a terminal.
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Start the server: `python app.py`
4. Open `http://127.0.0.1:5000` in your browser.

Bill information is stored temporarily in the browser session. The project does not use a database or provide payment processing.
