"""Configuration catalogue and distribution weights for synthetic e-commerce events."""

CATEGORIES_CATALOGUE = {
    "Electronics": [
        {"name": "Ultra-Slim 4K Monitor", "price_range": (18999.00, 45999.00)},
        {"name": "Wireless Noise-Canceling Headphones", "price_range": (4999.00, 19999.00)},
        {"name": "Mechanical RGB Gaming Keyboard", "price_range": (2499.00, 7999.00)},
        {"name": "Ergonomic Precision Mouse", "price_range": (999.00, 3499.00)},
        {"name": "Portable SSD 1TB NVMe", "price_range": (5999.00, 11999.00)},
        {"name": "Smart Watch Series 8", "price_range": (14999.00, 34999.00)},
    ],
    "Fashion": [
        {"name": "Tailored Slim-Fit Blazer", "price_range": (3499.00, 8999.00)},
        {"name": "Organic Cotton Minimalist Hoodie", "price_range": (1499.00, 3499.00)},
        {"name": "Designer Leather Sneakers", "price_range": (2999.00, 6999.00)},
        {"name": "Classic Aviator Sunglasses", "price_range": (1199.00, 3999.00)},
        {"name": "Vintage Denim Jacket", "price_range": (2499.00, 5999.00)},
    ],
    "Home & Living": [
        {"name": "Aroma Essential Oil Diffuser", "price_range": (799.00, 2499.00)},
        {"name": "Smart Ambient Floor Lamp", "price_range": (2499.00, 6999.00)},
        {"name": "Ergonomic Memory Foam Pillow", "price_range": (1299.00, 2999.00)},
        {"name": "Stainless Steel Pour-Over Kettle", "price_range": (1499.00, 3999.00)},
        {"name": "Bamboo Desk Organizer Set", "price_range": (699.00, 1799.00)},
    ],
    "Books & Media": [
        {"name": "Designing Data-Intensive Applications", "price_range": (1499.00, 2499.00)},
        {"name": "Clean Code: A Handbook of Agile Craft", "price_range": (899.00, 1899.00)},
        {"name": "System Design Interview Manual", "price_range": (1299.00, 2199.00)},
        {"name": "Deep Learning with Python", "price_range": (1499.00, 2299.00)},
    ],
    "Beauty & Health": [
        {"name": "Hydrating Hyaluronic Serum", "price_range": (599.00, 1499.00)},
        {"name": "Sonic Electric Toothbrush", "price_range": (1499.00, 3999.00)},
        {"name": "Natural Mineral Sunscreen SPF 50", "price_range": (499.00, 999.00)},
        {"name": "Deep Clean Ultrasonic Face Massager", "price_range": (1999.00, 4999.00)},
    ],
}

# Weighted category popularity so category charts show realistic differences
CATEGORY_WEIGHTS = {
    "Electronics": 0.28,
    "Fashion": 0.26,
    "Home & Living": 0.18,
    "Beauty & Health": 0.16,
    "Books & Media": 0.12,
}

EVENT_WEIGHTS = {
    "view": 0.67,
    "add_to_cart": 0.20,
    "purchase": 0.10,
    "return": 0.03,
}

DEVICES = [
    ("desktop", 0.42),
    ("mobile", 0.50),
    ("tablet", 0.08),
]

CITIES = [
    {"city": "Bengaluru", "country": "India", "weight": 0.15},
    {"city": "Mumbai", "country": "India", "weight": 0.15},
    {"city": "Delhi", "country": "India", "weight": 0.13},
    {"city": "Hyderabad", "country": "India", "weight": 0.10},
    {"city": "Pune", "country": "India", "weight": 0.09},
    {"city": "Chennai", "country": "India", "weight": 0.08},
    {"city": "Kolkata", "country": "India", "weight": 0.07},
    {"city": "Ahmedabad", "country": "India", "weight": 0.05},
    {"city": "Jaipur", "country": "India", "weight": 0.04},
    {"city": "Chandigarh", "country": "India", "weight": 0.03},
    {"city": "Surat", "country": "India", "weight": 0.03},
    {"city": "Lucknow", "country": "India", "weight": 0.02},
    {"city": "Kochi", "country": "India", "weight": 0.02},
    {"city": "Indore", "country": "India", "weight": 0.02},
    {"city": "Nagpur", "country": "India", "weight": 0.02},
]

# Traffic randomness settings (organic jitter + occasional short bursts)
JITTER_RANGE = (0.4, 1.6)
BURST_PROBABILITY = 0.08
BURST_LENGTH_RANGE = (3, 7)
BURST_SPEEDUP_RANGE = (2.0, 3.5)

DEFAULT_API_ENDPOINT = "http://127.0.0.1:8000/api/v1/events"

