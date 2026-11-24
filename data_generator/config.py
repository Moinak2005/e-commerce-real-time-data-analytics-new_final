"""Configuration catalogue and distribution weights for synthetic e-commerce events."""

CATEGORIES_CATALOGUE = {
    "Electronics": [
        {"name": "Ultra-Slim 4K Monitor", "price_range": (299.99, 699.99)},
        {"name": "Wireless Noise-Canceling Headphones", "price_range": (149.99, 349.99)},
        {"name": "Mechanical RGB Gaming Keyboard", "price_range": (79.99, 179.99)},
        {"name": "Ergonomic Precision Mouse", "price_range": (39.99, 99.99)},
        {"name": "Portable SSD 1TB NVMe", "price_range": (89.99, 159.99)},
        {"name": "Smart Watch Series 8", "price_range": (199.99, 429.99)},
    ],
    "Fashion": [
        {"name": "Tailored Slim-Fit Blazer", "price_range": (89.99, 219.99)},
        {"name": "Organic Cotton Minimalist Hoodie", "price_range": (45.00, 85.00)},
        {"name": "Designer Leather Sneakers", "price_range": (69.99, 149.99)},
        {"name": "Classic Aviator Sunglasses", "price_range": (49.99, 119.99)},
        {"name": "Vintage Denim Jacket", "price_range": (59.99, 129.99)},
    ],
    "Home & Living": [
        {"name": "Aroma Essential Oil Diffuser", "price_range": (24.99, 54.99)},
        {"name": "Smart Ambient Floor Lamp", "price_range": (69.99, 159.99)},
        {"name": "Ergonomic Memory Foam Pillow", "price_range": (34.99, 79.99)},
        {"name": "Stainless Steel Pour-Over Kettle", "price_range": (39.99, 89.99)},
        {"name": "Bamboo Desk Organizer Set", "price_range": (19.99, 44.99)},
    ],
    "Books & Media": [
        {"name": "Designing Data-Intensive Applications", "price_range": (34.99, 49.99)},
        {"name": "Clean Code: A Handbook of Agile Craft", "price_range": (29.99, 44.99)},
        {"name": "System Design Interview Manual", "price_range": (39.99, 54.99)},
        {"name": "Deep Learning with Python", "price_range": (38.00, 52.00)},
    ],
    "Beauty & Health": [
        {"name": "Hydrating Hyaluronic Serum", "price_range": (18.99, 42.99)},
        {"name": "Sonic Electric Toothbrush", "price_range": (39.99, 99.99)},
        {"name": "Natural Mineral Sunscreen SPF 50", "price_range": (16.99, 29.99)},
        {"name": "Deep Clean Ultrasonic Face Massager", "price_range": (49.99, 119.99)},
    ],
}

EVENT_WEIGHTS = {
    "view": 0.70,
    "add_to_cart": 0.20,
    "purchase": 0.10,
}

DEVICES = [
    ("desktop", 0.45),
    ("mobile", 0.45),
    ("tablet", 0.10),
]

CITIES = [
    {"city": "Bengaluru", "country": "India"},
    {"city": "Mumbai", "country": "India"},
    {"city": "Delhi", "country": "India"},
    {"city": "Hyderabad", "country": "India"},
    {"city": "Pune", "country": "India"},
    {"city": "Chennai", "country": "India"},
    {"city": "San Francisco", "country": "United States"},
    {"city": "New York", "country": "United States"},
    {"city": "London", "country": "United Kingdom"},
    {"city": "Tokyo", "country": "Japan"},
    {"city": "Berlin", "country": "Germany"},
    {"city": "Singapore", "country": "Singapore"},
]

DEFAULT_API_ENDPOINT = "http://127.0.0.1:8000/api/v1/events"

