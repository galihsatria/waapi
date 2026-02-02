# WhatsApp Communication API

A Python-based API to automate sending WhatsApp messages using a headless Chromium browser.

## Features

- **Headless Operation**: Runs in the background without a visible browser window
- **QR Code Login**: Displays QR code in terminal for WhatsApp authentication
- **Session Persistence**: Saves login state to avoid repeated QR scanning
- **REST API**: Simple API endpoints to send messages

## Installation

1. Install dependencies:
```bash
pip install -r requirements.txt -t ./lib
```

2. Install Playwright browsers:
```bash
PYTHONPATH=./lib python3 -m playwright install chromium
```

## Usage

### Starting the Server

```bash
chmod +x run.sh
./run.sh
```

Or run directly:
```bash
PYTHONPATH=./lib python3 main.py
```

### First-Time Login

When you start the server for the first time, a QR code will be displayed in the terminal. Scan this QR code with your WhatsApp mobile app to log in.

The session will be saved in `session_data/` directory, so subsequent starts won't require scanning again.

### API Endpoints

#### Check Status
```
GET /
```
Returns the API status and WhatsApp client readiness.

#### Send Message
```
POST /send
Content-Type: application/json

{
    "phone": "+1234567890",
    "message": "Hello from the API!"
}
```

**Note**: Phone number should include country code (e.g., `+6281234567890` or `6281234567890`).

### API Documentation

Once the server is running, you can access the interactive API documentation at:
- Swagger UI: `http://localhost:8088/docs`
- ReDoc: `http://localhost:8088/redoc`

## Project Structure

```
waapi/
├── main.py           # FastAPI application
├── wa_client.py      # WhatsApp client using Playwright
├── requirements.txt  # Python dependencies
├── run.sh           # Startup script
├── lib/             # Local package installation
└── session_data/    # WhatsApp session storage (created on first login)
```

## Running as a Background Service

To run as a systemd service, create `/etc/systemd/system/waapi.service`:

```ini
[Unit]
Description=WhatsApp Communication API
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/path/to/waapi
ExecStart=/bin/bash run.sh
Restart=always

[Install]
WantedBy=multi-user.target
```

Then enable and start:
```bash
sudo systemctl enable waapi
sudo systemctl start waapi
```

## Troubleshooting

- **QR Code not displaying**: Make sure you're running in a terminal that supports ASCII characters
- **Login expires**: Delete the `session_data/` directory and restart to re-authenticate
- **Browser issues**: Run `PYTHONPATH=./lib python3 -m playwright install-deps` to install system dependencies

## License

MIT License
