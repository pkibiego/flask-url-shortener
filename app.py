import sqlite3
import hashlib
import re
import os
import tempfile
from datetime import datetime
from flask import Flask, request, jsonify, redirect, g

app = Flask(__name__)
DATABASE = os.path.join(tempfile.gettempdir(), 'shortener.db')

# Regex for URL validation
URL_REGEX = re.compile(r'^https?://[^\s/$.?#].[^\s]*$')


def get_db():
    """Get database connection for current request context."""
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        # Use a separate connection for init to avoid closing g.db
        init_db()
    return g.db


@app.teardown_appcontext
def close_db(error):
    """Close database connection at end of request."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db(db=None):
    """Initialize database schema."""
    conn = db or sqlite3.connect(DATABASE)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS links (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code  TEXT    UNIQUE NOT NULL,
            long_url    TEXT    NOT NULL,
            created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
            clicks      INTEGER NOT NULL DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()


def generate_short_code(long_url):
    """Generate a 6-character short code from truncated SHA-256."""
    timestamp = datetime.utcnow().isoformat()
    data = long_url + timestamp
    sha256_hash = hashlib.sha256(data.encode()).hexdigest()
    return sha256_hash[:6]


def is_valid_url(url):
    """Validate URL has http/https scheme and matches regex."""
    if not url or not isinstance(url, str):
        return False
    if not URL_REGEX.match(url):
        return False
    return True


@app.errorhandler(400)
def bad_request(error):
    """Handle 400 Bad Request."""
    return jsonify({'error': 'invalid_json' if 'json' in str(error).lower() else 'missing_field', 'message': str(error)}), 400


@app.errorhandler(404)
def not_found(error):
    """Handle 404 Not Found."""
    return jsonify({'error': 'not_found', 'message': 'Resource not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 Internal Server Error."""
    return jsonify({'error': 'internal_error', 'message': 'An unexpected error occurred'}), 500


# API Endpoints

@app.route('/api/links', methods=['POST'])
def create_link():
    """Create a new short link."""
    try:
        data = request.get_json()
    except Exception:
        return jsonify({'error': 'invalid_json', 'message': 'Invalid JSON body'}), 400

    if not data or 'url' not in data:
        return jsonify({'error': 'missing_field', 'message': 'Missing required field: url'}), 400

    long_url = data['url']

    if not is_valid_url(long_url):
        return jsonify({'error': 'invalid_url', 'message': 'URL must be valid http or https'}), 400

    db = get_db()
    cursor = db.cursor()

    # Try to generate unique short code (retry once on collision)
    for attempt in range(2):
        short_code = generate_short_code(long_url)
        try:
            cursor.execute(
                'INSERT INTO links (short_code, long_url) VALUES (?, ?)',
                (short_code, long_url)
            )
            db.commit()
            link_id = cursor.lastrowid
            return jsonify({
                'id': link_id,
                'short_code': short_code,
                'long_url': long_url,
                'created_at': datetime.utcnow().isoformat(),
                'clicks': 0
            }), 201
        except sqlite3.IntegrityError:
            # Collision, retry once
            if attempt == 1:
                return jsonify({'error': 'conflict', 'message': 'Failed to generate unique short code'}), 409

    return jsonify({'error': 'internal_error', 'message': 'Server error generating short code'}), 500


@app.route('/api/links', methods=['GET'])
def list_links():
    """List all links with pagination."""
    try:
        limit = min(int(request.args.get('limit', 20)), 100)
    except ValueError:
        limit = 20
    try:
        offset = int(request.args.get('offset', 0))
    except ValueError:
        offset = 0

    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT COUNT(*) FROM links')
    total = cursor.fetchone()[0]

    cursor.execute(
        'SELECT id, short_code, long_url, created_at, clicks FROM links ORDER BY id DESC LIMIT ? OFFSET ?',
        (limit, offset)
    )
    rows = cursor.fetchall()

    items = [
        {
            'id': row['id'],
            'short_code': row['short_code'],
            'long_url': row['long_url'],
            'created_at': row['created_at'],
            'clicks': row['clicks']
        }
        for row in rows
    ]

    return jsonify({
        'total': total,
        'limit': limit,
        'offset': offset,
        'items': items
    })


@app.route('/api/links/<int:link_id>', methods=['GET'])
def get_link(link_id):
    """Get a single link by ID."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT id, short_code, long_url, created_at, clicks FROM links WHERE id = ?', (link_id,))
    row = cursor.fetchone()

    if not row:
        return jsonify({'error': 'not_found', 'message': 'Link not found'}), 404

    return jsonify({
        'id': row['id'],
        'short_code': row['short_code'],
        'long_url': row['long_url'],
        'created_at': row['created_at'],
        'clicks': row['clicks']
    })


@app.route('/api/links/<int:link_id>', methods=['PUT'])
def update_link(link_id):
    """Update a link's target URL."""
    try:
        data = request.get_json()
    except Exception:
        return jsonify({'error': 'invalid_json', 'message': 'Invalid JSON body'}), 400

    if not data or 'url' not in data:
        return jsonify({'error': 'missing_field', 'message': 'Missing required field: url'}), 400

    new_url = data['url']

    if not is_valid_url(new_url):
        return jsonify({'error': 'invalid_url', 'message': 'URL must be valid http or https'}), 400

    db = get_db()
    cursor = db.cursor()
    cursor.execute('UPDATE links SET long_url = ? WHERE id = ?', (new_url, link_id))

    if cursor.rowcount == 0:
        return jsonify({'error': 'not_found', 'message': 'Link not found'}), 404

    db.commit()

    # Fetch updated link
    cursor.execute('SELECT id, short_code, long_url, created_at, clicks FROM links WHERE id = ?', (link_id,))
    row = cursor.fetchone()
    return jsonify({
        'id': row['id'],
        'short_code': row['short_code'],
        'long_url': row['long_url'],
        'created_at': row['created_at'],
        'clicks': row['clicks']
    })


@app.route('/api/links/<int:link_id>', methods=['DELETE'])
def delete_link(link_id):
    """Delete a link by ID."""
    db = get_db()
    cursor = db.cursor()

    # First check if exists
    cursor.execute('SELECT id FROM links WHERE id = ?', (link_id,))
    if not cursor.fetchone():
        return jsonify({'error': 'not_found', 'message': 'Link not found'}), 404

    cursor.execute('DELETE FROM links WHERE id = ?', (link_id,))
    db.commit()

    return '', 204


@app.route('/<short_code>', methods=['GET'])
def redirect_link(short_code):
    """Redirect short code to long URL and increment clicks."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT id, long_url FROM links WHERE short_code = ?', (short_code,))
    row = cursor.fetchone()

    if not row:
        return jsonify({'error': 'not_found', 'message': 'Short code not found'}), 404

    # Increment clicks
    cursor.execute('UPDATE links SET clicks = clicks + 1 WHERE id = ?', (row['id'],))
    db.commit()

    return redirect(row['long_url'])


@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get click count statistics."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT COUNT(*) as total_links, COALESCE(SUM(clicks), 0) as total_clicks FROM links')
    row = cursor.fetchone()

    return jsonify({
        'total_links': row['total_links'],
        'total_clicks': row['total_clicks']
    })


if __name__ == '__main__':
    # Initialize DB before first run
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
