# QR Generator — Full-Stack Application

> A full-stack QR code generator with a cyberpunk-styled frontend, a Flask backend for image generation, and an AWS Lambda function for serverless logging to S3.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Architecture & How the Files Work Together](#architecture--how-the-files-work-together)
- [Prerequisites](#prerequisites)
- [Installation & Setup](#installation--setup)
  - [1. Clone the Repository](#1-clone-the-repository)
  - [2. Set Up the Flask Backend](#2-set-up-the-flask-backend)
  - [3. Deploy the AWS Lambda Function](#3-deploy-the-aws-lambda-function)
  - [4. Configure Environment Variables](#4-configure-environment-variables)
  - [5. Run the Application](#5-run-the-application)
- [Service Interactions](#service-interactions)
- [Feature Reference](#feature-reference)
- [Environment Variables](#environment-variables)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

---

## Project Overview

This application allows users to generate styled, customisable QR codes through a browser-based UI. Users can enter any URL, choose foreground and background colours, and optionally upload a logo that is embedded at the centre of the QR code as a circular image with a white border.

Every generation event is automatically logged to an Amazon S3 bucket via an AWS Lambda function, providing a serverless audit trail without adding latency to the user experience.

---

## Architecture & How the Files Work Together

```
┌─────────────────────────────────┐
│         index.htm               │
│   (Browser / Frontend)          │
│                                 │
│  • URL input + colour pickers   │
│  • Logo drag-and-drop upload    │
│  • Sends FormData via POST      │
│  • Displays returned QR image   │
│  • Shows Lambda log status      │
└────────────┬────────────────────┘
             │  HTTP POST (multipart/form-data)
             │  Fields: url, fg_color, bg_color, logo (optional)
             ▼
┌─────────────────────────────────┐
│          app.py                 │
│   (Flask Backend — port 5000)   │
│                                 │
│  • Validates input              │
│  • Generates styled QR code     │
│  • Embeds circular logo         │
│  • Returns base64 PNG           │
│  • Calls Lambda Function URL    │
└────────────┬────────────────────┘
             │  HTTP POST (JSON payload)
             │  Fields: timestamp, url, s3_bucket
             ▼
┌─────────────────────────────────┐
│      lambda_function.py         │
│   (AWS Lambda + S3)             │
│                                 │
│  • Receives log payload         │
│  • Assigns unique log ID        │
│  • Writes JSON log to S3        │
│  • Returns status + S3 key      │
└─────────────────────────────────┘
```

The three files are independent layers. The frontend communicates exclusively with the Flask backend. The Flask backend communicates with Lambda. Lambda communicates with S3. No direct coupling exists between the frontend and AWS services.

---

## Prerequisites

Before running this project, ensure you have the following installed and configured.

**Local machine:**

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.9+ | `python --version` |
| pip | Latest | Bundled with Python |
| A web browser | Any modern | For the frontend |

**AWS (for logging):**

| Requirement | Notes |
|---|---|
| AWS Account | Free tier is sufficient |
| S3 Bucket | Create one in `ap-south-1` or your preferred region |
| Lambda Function | Python 3.12 runtime |
| IAM Role for Lambda | Must have `s3:PutObject` permission on your bucket 
| And API for Lambda | 

---

## Installation & Setup

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd qr-generator
```

### 2. Set Up the Flask Backend

**Create and activate a virtual environment:**

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

**Install dependencies:**

```bash
pip install flask , flask-cors , qrcode[pil] , Pillow , requests and gunicorn(for flask running on the backgroud)

```

Full dependency list:

```
flask
flask-cors
qrcode[pil]
Pillow
requests
gunicorn
```


### 3. Deploy the AWS Lambda Function

**Step 1 — Package the function:**

```bash
zip lambda.zip lambda_function.py
```

**Step 2 — Create the Lambda function:**

1. Open the [AWS Lambda Console](https://console.aws.amazon.com/lambda)
2. Click **Create function** → **Author from scratch**
3. Set the runtime to **Python 3.12**
4. Attach an execution role with `s3:PutObject` permission on your S3 bucket

**Step 3 — Upload the code:**

1. In the Lambda console, go to **Code** → **Upload from** → **.zip file**
2. Upload `lambda.zip`
 (copy code and paste in the lambda funcation)

**Step 4 — Set the environment variable:**

In **Configuration** → **Environment variables**, add:

```
S3_BUCKET_NAME = your-s3-bucket-name
```


**Step 5 — Enable a Function URL:**

1. Go to **Configuration** → **Function URL**
2. Click **Create function URL**
3. Set **Auth type** to `NONE` (for quick start; use `AWS_IAM` in production)
4. Copy the generated Function URL — you will need it in the next step

### 4. Configure Environment Variables

Set these environment variables on the machine running `app.py`:

```bash
# macOS / Linux
export LAMBDA_FUNCTION_URL="https://<your-lambda-url>.lambda-url.<region>.on.aws/"
export S3_BUCKET_NAME="your-s3-bucket-name"
export PORT=5000

# Windows (Command Prompt)
set LAMBDA_FUNCTION_URL=https://<your-lambda-url>.lambda-url.<region>.on.aws/
set S3_BUCKET_NAME=your-s3-bucket-name
set PORT=5000
```

Alternatively, create a `.env` file and load it with a library such as `python-dotenv`.

### 5. Run the Application

**Start the Flask backend:**

```bash
python app.py
```

You should see:

```
* Running on http://0.0.0.0:5000
```

**Open the frontend:**

Open `index.htm` directly in your browser (double-click the file), or serve it via any static file server.

> **Note:** The frontend is hardcoded to call `http://your_ip_address:5000/`. If you are running Flask locally, update the `API` constant at the top of the `<script>` block in `index.htm` to `http://localhost:5000/`.

---

## Service Interactions

### Frontend → Flask

The browser sends a `multipart/form-data` POST request to the Flask `/` endpoint with:

| Field | Type | Required | Description |
|---|---|---|---|
| `url` | string | Yes | The URL to encode in the QR code |
| `fg_color` | string | No | Foreground hex colour (default: `#0d1820`) |
| `bg_color` | string | No | Background hex colour (default: `#ffffff`) |
| `logo` | file | No | Image file to embed at the centre |

Flask returns a JSON response:

```json
{
  "success": true,
  "image": "<base64-encoded PNG>",
  "lambda_status": {
    "status": "logged",
    "key": "logs/2025/05/24/<uuid>.json"
  }
}
```

### Flask → Lambda

After generating the QR image, Flask sends a JSON POST to the Lambda Function URL:

```json
{
  "timestamp": "2025-05-24T10:30:00Z",
  "url": "https://example.com",
  "s3_bucket": "your-s3-bucket-name"
}
```

Lambda responds with the S3 key where the log was written.

### Lambda → S3

Lambda writes a JSON log file to S3 at a date-partitioned path:

```
logs/YYYY/MM/DD/<uuid>.json
```

Example log entry:

```json
{
  "log_id": "a1b2c3d4-...",
  "logged_at": "2025-05-24T10:30:00Z",
  "timestamp": "2025-05-24T10:30:00Z",
  "url": "https://example.com",
  "s3_bucket": "your-s3-bucket-name"
}
```

---

## Feature Reference

| Feature | Details |
|---|---|
| QR error correction | `ERROR_CORRECT_H` (30% damage tolerance — needed for logo embedding) |
| Module style | Rounded corners via `RoundedModuleDrawer` |
| Colour customisation | Foreground and background independently set via colour pickers |
| Logo embedding | Circular crop, white circular border, centred at 25% of QR width |
| Logo formats | PNG, JPG, SVG, WEBP |
| Output format | PNG, returned as base64 |
| Download | One-click download with timestamped filename |
| Logging | Serverless via Lambda + S3, non-blocking |

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `LAMBDA_FUNCTION_URL` | *(hardcoded fallback)* | Full URL of the Lambda Function URL endpoint |
| `S3_BUCKET_NAME` | `your-bucket-name` | S3 bucket name for log storage |
| `PORT` | `5000` | Port for the Flask development server |

---

## Project Structure

```
qr-generator/
├── index.htm              # Frontend — single-page UI (HTML + CSS + JS)
├── app.py                 # Backend — Flask API server
├── lambda_function.py     # AWS Lambda — S3 logging function
└── README.md
```

---

## Troubleshooting

### Flask / Backend

**`ModuleNotFoundError: No module named 'qrcode'`**

The required packages are not installed. Run:

```bash
pip install flask flask-cors qrcode[pil] Pillow requests
```

Make sure your virtual environment is activated before running `pip install` and before running `python app.py`.

---

**`OSError: [Errno 98] Address already in use`**

Port 5000 is already occupied. Either stop the other process or run Flask on a different port:

```bash
export PORT=5001
python app.py
```

---

**`CORS error` in the browser console**

The frontend origin is blocked by the backend. `flask-cors` is already installed and `CORS(app)` is applied in `app.py`, so this usually means the package is missing from the environment. Reinstall:

```bash
pip install flask-cors
```

---

**QR code generates but logo is not circular / appears square**

You are running the original `app.py` before the circular logo patch was applied. The fixed version clips the logo to a circle using an ellipse mask and draws a white circular border. Make sure your `app.py` includes the `from PIL import ImageDraw` block and the `circle_mask` / `border_mask` logic inside the `if logo_file:` block.

---

**`ValueError: unknown color specifier`**

An invalid hex colour string was passed. Ensure both `fg_color` and `bg_color` are valid CSS hex values (e.g. `#ff0000`). The frontend colour pickers always produce valid hex, so this typically only occurs when calling the API directly.

---

### Frontend

**QR code does not appear / network error**

The `API` constant in `index.htm` points to a remote server IP. If you are running Flask locally, open `index.htm` in a text editor and change:

```javascript
const API = "http://your-ip-address:5000/";
```

to:

```javascript
const API = "http://localhost:5000/";
```

---

**Download button does nothing**

The download button only activates after a QR code has been successfully generated. If `currentQrDataUrl` is null (e.g. after clicking Cancel), generate a new QR first.

---

### AWS Lambda & S3

**Lambda status shows `"status": "skipped"`**

`LAMBDA_FUNCTION_URL` is not set in the Flask environment. Export the variable and restart Flask:

```bash
export LAMBDA_FUNCTION_URL="https://<your-url>.lambda-url.<region>.on.aws/"
```

---

**Lambda status shows `"status": "error"` with a timeout message**

Flask could not reach the Lambda Function URL within 6 seconds. Possible causes:

- The Lambda Function URL is incorrect or was deleted
- A firewall or security group is blocking outbound requests from your server
- Lambda cold start exceeded the timeout (unlikely but possible — increase the `timeout` value in `_call_lambda` if needed)

---

**Lambda returns `403 Forbidden`**

The Function URL has Auth type set to `AWS_IAM`. Either switch it to `NONE` in the Lambda console, or implement SigV4 request signing in the `_call_lambda` function.

---

**S3 logs are not appearing**

1. Verify the Lambda execution role has `s3:PutObject` permission on `arn:aws:s3:::your-bucket-name/*`
2. Confirm `S3_BUCKET_NAME` in the Lambda environment variables matches the actual bucket name
3. Check the Lambda **Monitor** tab → **CloudWatch Logs** for error messages

---

**`AccessDenied` error in Lambda CloudWatch logs**

The IAM role attached to Lambda lacks permission to write to S3. Attach the following inline policy to the Lambda execution role (replace `your-bucket-name`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::your-bucket-name/*"
    }
  ]
}
```
