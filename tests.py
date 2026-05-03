import pytest
import sys
import os
import tempfile

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import app, DATABASE, init_db, generate_short_code, is_valid_url


@pytest.fixture
def client():
    """Create test client with in-memory DB for each test."""
    app.config['TESTING'] = True
    
    # Use a unique DB for testing per test run
    test_db = os.path.join(tempfile.gettempdir(), 'test_shortener.db')
    
    # Patch DATABASE
    import app as app_module
    original_db = app_module.DATABASE
    app_module.DATABASE = test_db
    
    # Initialize fresh DB
    init_db()
    
    with app.test_client() as client:
        yield client
    
    # Cleanup
    try:
        os.remove(test_db)
    except OSError:
        pass
    app_module.DATABASE = original_db


# Helper tests

def test_generate_short_code():
    """Test short code generation."""
    code1 = generate_short_code('https://example.com')
    code2 = generate_short_code('https://example.com')

    # Should be 6 chars, alphanumeric
    assert len(code1) == 6
    assert code1.isalnum()

    # Should be different due to timestamp
    assert code1 != code2


def test_is_valid_url():
    """Test URL validation."""
    # Valid URLs
    assert is_valid_url('https://example.com') is True
    assert is_valid_url('http://example.com/path') is True
    assert is_valid_url('https://example.com/path?query=1') is True
    
    # Invalid URLs
    assert is_valid_url('ftp://example.com') is False
    assert is_valid_url('example.com') is False
    assert is_valid_url('https://') is False
    assert is_valid_url('') is False
    assert is_valid_url(None) is False
    assert is_valid_url(123) is False


# Endpoint tests

def test_create_link(client):
    """Test POST /api/links - create link."""
    # Valid create
    response = client.post('/api/links', json={'url': 'https://example.com'})
    assert response.status_code == 201
    data = response.get_json()
    assert data['short_code'] is not None
    assert data['long_url'] == 'https://example.com'
    assert data['clicks'] == 0
    assert 'id' in data
    assert 'created_at' in data

    # Missing URL
    response = client.post('/api/links', json={})
    assert response.status_code == 400
    data = response.get_json()
    assert data['error'] == 'missing_field'

    # Invalid URL
    response = client.post('/api/links', json={'url': 'not-a-url'})
    assert response.status_code == 400
    assert response.get_json()['error'] == 'invalid_url'

    # Missing body
    response = client.post('/api/links', data='{}', content_type='application/json')
    assert response.status_code == 400

    # Empty body
    response = client.post('/api/links')
    assert response.status_code == 400


def test_list_links_empty(client):
    """Test GET /api/links when empty."""
    response = client.get('/api/links')
    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 0
    assert data['limit'] == 20
    assert data['offset'] == 0
    assert data['items'] == []


def test_list_links_with_items(client):
    """Test GET /api/links with items."""
    # Create a link first
    client.post('/api/links', json={'url': 'https://example.com'})

    response = client.get('/api/links')
    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 1
    assert len(data['items']) == 1
    assert data['items'][0]['long_url'] == 'https://example.com'


def test_list_links_pagination(client):
    """Test GET /api/links with pagination."""
    # Create multiple links
    for i in range(5):
        client.post('/api/links', json={'url': f'https://example{i}.com'})

    # Test limit
    response = client.get('/api/links?limit=2')
    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 5
    assert data['limit'] == 2
    assert len(data['items']) == 2

    # Test offset
    response = client.get('/api/links?offset=3')
    data = response.get_json()
    assert len(data['items']) == 2  # 5 total - 3 offset


def test_get_link_exists(client):
    """Test GET /api/links/<id> when link exists."""
    # Create a link
    create_response = client.post('/api/links', json={'url': 'https://example.com'})
    link_id = create_response.get_json()['id']

    # Get the link
    response = client.get(f'/api/links/{link_id}')
    assert response.status_code == 200
    data = response.get_json()
    assert data['id'] == link_id
    assert data['long_url'] == 'https://example.com'


def test_get_link_not_found(client):
    """Test GET /api/links/<id> when link not found."""
    response = client.get('/api/links/99999')
    assert response.status_code == 404
    data = response.get_json()
    assert data['error'] == 'not_found'


def test_update_link(client):
    """Test PUT /api/links/<id> - update link."""
    # Create a link
    create_response = client.post('/api/links', json={'url': 'https://example.com'})
    link_id = create_response.get_json()['id']

    # Update the link
    response = client.put(f'/api/links/{link_id}', json={'url': 'https://newexample.com'})
    assert response.status_code == 200
    data = response.get_json()
    assert data['long_url'] == 'https://newexample.com'

    # Update with invalid URL
    response = client.put(f'/api/links/{link_id}', json={'url': 'not-a-url'})
    assert response.status_code == 400

    # Update non-existent
    response = client.put('/api/links/99999', json={'url': 'https://example.com'})
    assert response.status_code == 404


def test_delete_link(client):
    """Test DELETE /api/links/<id> - delete link."""
    # Create a link
    create_response = client.post('/api/links', json={'url': 'https://example.com'})
    link_id = create_response.get_json()['id']

    # Delete the link
    response = client.delete(f'/api/links/{link_id}')
    assert response.status_code == 204

    # Verify it's gone
    response = client.get(f'/api/links/{link_id}')
    assert response.status_code == 404

    # Delete non-existent
    response = client.delete('/api/links/99999')
    assert response.status_code == 404


def test_redirect_exists(client):
    """Test GET /<code> - redirect with click increment."""
    # Create a link
    create_response = client.post('/api/links', json={'url': 'https://example.com'})
    short_code = create_response.get_json()['short_code']

    # Access redirect
    response = client.get(f'/{short_code}', follow_redirects=False)
    assert response.status_code == 302
    assert 'https://example.com' in response.headers['Location']

    # Verify click was counted - access via a fresh client request
    response2 = client.get('/api/stats')
    assert response2.status_code == 200
    stats = response2.get_json()
    assert stats['total_clicks'] == 1


def test_redirect_not_found(client):
    """Test GET /<code> - redirect for non-existent code."""
    response = client.get('/nonexistent')
    assert response.status_code == 404
    data = response.get_json()
    assert data['error'] == 'not_found'


def test_stats(client):
    """Test GET /api/stats - click statistics."""
    # Empty stats
    response = client.get('/api/stats')
    assert response.status_code == 200
    data = response.get_json()
    assert data['total_links'] == 0
    assert data['total_clicks'] == 0

    # Create links and click them
    for i in range(3):
        client.post('/api/links', json={'url': f'https://example{i}.com'})

    # Click one
    response = client.post('/api/links', json={'url': 'https://clickme.com'})
    short_code = response.get_json()['short_code']
    client.get(f'/{short_code}', follow_redirects=False)

    # Check stats
    response = client.get('/api/stats')
    data = response.get_json()
    assert data['total_links'] == 4
    assert data['total_clicks'] == 1


def test_invalid_json_body(client):
    """Test handling of invalid JSON body."""
    response = client.post('/api/links', data='not json', content_type='application/json')
    assert response.status_code == 400


def test_undefined_route(client):
    """Test undefined route returns 404 with JSON."""
    response = client.get('/undefined/route')
    assert response.status_code == 404
    data = response.get_json()
    assert 'error' in data
