# Flask URL Shortener API PoC

A simple Proof of Concept (PoC) for a URL shortener API built with Flask and SQLite. This service allows users to shorten long URLs into 6-character codes and track the number of clicks for each link.

## Quick Start

### Prerequisites
- Python 3.x
- pip

### Installation & Running
1. Clone the repository:
   ```bash
   git clone https://github.com/pkibiego/flask-url-shortener.git
   cd flask-url-shortener
   ```
2. Install Flask:
   ```bash
   pip install flask
   ```
3. Run the application:
   ```bash
   python app.py
   ```
The server will start at `http://0.0.0.0:5000`.

## API Documentation

| Endpoint | Method | Description | Parameters/Body |
| :--- | :--- | :--- | :--- |
| `/api/links` | `POST` | Create a new short link | Body: `{"url": "string"}` |
| `/api/links` | `GET` | List all short links | Query: `limit` (int), `offset` (int) |
| `/api/links/<<idid>` | `GET` | Get link details by ID | Path: `id` (int) |
| `/api/links/<<idid>` | `PUT` | Update target URL by ID | Path: `id` (int), Body: `{"url": "string"}` |
| `/api/links/<<idid>` | `DELETE` | Delete a link by ID | Path: `id` (int) |
| `/api/stats` | `GET` | Get global usage statistics | None |
| `/<<codecode\>` | `GET` | Redirect short code to URL | Path: `code` (string) |

### Example curl Commands

**Create a link:**
```bash
curl -X POST -H "Content-Type: application/json" -d '{"url": "https://www.google.com"}' http://localhost:5000/api/links
```

**List links:**
```bash
curl http://localhost:5000/api/links?limit=10&offset=0
```

**Get link by ID:**
```bash
curl http://localhost:5000/api/links/1
```

**Update a link:**
```bash
curl -X PUT -H "Content-Type: application/json" -d '{"url": "https://www.bing.com"}' http://localhost:5000/api/links/1
```

**Delete a link:**
```bash
curl -X DELETE http://localhost:5000/api/links/1
```

**Get stats:**
```bash
curl http://localhost:5000/api/stats
```

**Redirect (Use browser or curl -L):**
```bash
curl -L http://localhost:5000/abc123
```

## Project Structure
```text
flask-url-shortener/
├── app.py          # Main application logic, API routes and SQLite handlers
└── README.md       # Project documentation
```
