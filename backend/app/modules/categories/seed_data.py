"""Canonical 19 main categories, subcategories, icons, images, and attribute schemas."""

from typing import Any

# All category studio photography assets live under /images/categories/ in apps/web
# and can also be overridden cleanly per category in PostgreSQL by Admin.
INITIAL_CATEGORY_TREE: list[dict[str, Any]] = [
    {
        "slug": "electronics",
        "name": "Electronics",
        "description": "Projectors, smart gadgets, e-readers, power banks, and everyday tech.",
        "icon_name": "zap",
        "image_url": None,
        "sort_order": 1,
        "attribute_schema": [
            {"key": "brand", "label": "Brand", "type": "text", "placeholder": "e.g. Anker, Sony"},
            {
                "key": "model",
                "label": "Model",
                "type": "text",
                "placeholder": "Model name or number",
            },
            {
                "key": "power_type",
                "label": "Power Source",
                "type": "select",
                "options": ["Battery", "AC Adapter", "USB-C"],
            },
        ],
        "subcategories": [
            {"slug": "projectors", "name": "Projectors", "icon_name": "monitor"},
            {"slug": "tablets-ereaders", "name": "Tablets & E-Readers", "icon_name": "tablet"},
            {"slug": "power-stations", "name": "Portable Power Stations", "icon_name": "battery"},
            {"slug": "smart-gadgets", "name": "Smart Devices", "icon_name": "cpu"},
        ],
    },
    {
        "slug": "cameras-drones",
        "name": "Cameras & Drones",
        "description": "DSLR & mirrorless bodies, lenses, aerial drones, action cams, and gimbals.",
        "icon_name": "camera",
        "image_url": "/images/categories/cameras-drones.jpg",
        "sort_order": 2,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand",
                "type": "text",
                "placeholder": "Sony, Canon, DJI, GoPro",
            },
            {
                "key": "mount",
                "label": "Lens / System Mount",
                "type": "text",
                "placeholder": "e.g. Sony E, Canon RF",
            },
            {
                "key": "resolution",
                "label": "Video / Sensor Spec",
                "type": "text",
                "placeholder": "e.g. 4K60 / 33MP Full Frame",
            },
            {
                "key": "batteries_included",
                "label": "Batteries Included",
                "type": "number",
                "placeholder": "e.g. 2",
            },
        ],
        "subcategories": [
            {"slug": "dslr-cameras", "name": "DSLR Cameras", "icon_name": "camera"},
            {"slug": "mirrorless-cameras", "name": "Mirrorless Cameras", "icon_name": "camera"},
            {"slug": "lenses", "name": "Lenses", "icon_name": "aperture"},
            {"slug": "drones", "name": "Drones", "icon_name": "navigation"},
            {"slug": "action-cameras", "name": "Action Cameras", "icon_name": "video"},
            {"slug": "gimbals", "name": "Gimbals", "icon_name": "sliders"},
        ],
    },
    {
        "slug": "gaming",
        "name": "Gaming",
        "description": "Next-gen consoles, extra controllers, VR headsets, and racing wheels.",
        "icon_name": "gamepad",
        "image_url": "/images/categories/gaming.jpg",
        "sort_order": 3,
        "attribute_schema": [
            {
                "key": "platform",
                "label": "Platform",
                "type": "select",
                "options": ["PlayStation", "Xbox", "Nintendo", "PC / VR"],
            },
            {
                "key": "controllers_count",
                "label": "Controllers Included",
                "type": "number",
                "placeholder": "e.g. 2",
            },
            {
                "key": "storage_gb",
                "label": "Storage",
                "type": "text",
                "placeholder": "e.g. 1TB SSD",
            },
        ],
        "subcategories": [
            {"slug": "gaming-consoles", "name": "Gaming Consoles", "icon_name": "gamepad"},
            {"slug": "controllers", "name": "Controllers", "icon_name": "gamepad"},
            {"slug": "vr-headsets", "name": "VR Headsets", "icon_name": "eye"},
            {"slug": "gaming-accessories", "name": "Gaming Accessories", "icon_name": "headphones"},
        ],
    },
    {
        "slug": "audio-video",
        "name": "Audio & Video",
        "description": "Wireless mics, studio lighting, audio interfaces, and monitors.",
        "icon_name": "mic",
        "image_url": "/images/categories/audio-video.jpg",
        "sort_order": 4,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand",
                "type": "text",
                "placeholder": "Rode, Shure, Aputure",
            },
            {
                "key": "connectivity",
                "label": "Connectivity",
                "type": "select",
                "options": ["XLR", "USB-C", "3.5mm TRS", "Wireless 2.4GHz"],
            },
            {
                "key": "wattage_output",
                "label": "Power / Output",
                "type": "text",
                "placeholder": "e.g. 200W LED or 48kHz",
            },
        ],
        "subcategories": [
            {"slug": "microphones", "name": "Microphones & Wireless Kits", "icon_name": "mic"},
            {"slug": "studio-lighting", "name": "Studio Lighting", "icon_name": "sun"},
            {
                "slug": "headphones-monitors",
                "name": "Headphones & Monitors",
                "icon_name": "headphones",
            },
            {
                "slug": "mixers-recorders",
                "name": "Audio Recorders & Mixers",
                "icon_name": "sliders",
            },
        ],
    },
    {
        "slug": "computers-accessories",
        "name": "Computers & Accessories",
        "description": "Workstation laptops, portable monitors, docking stations, and tablets.",
        "icon_name": "laptop",
        "image_url": "/images/categories/computers-accessories.jpg",
        "sort_order": 5,
        "attribute_schema": [
            {
                "key": "processor",
                "label": "Processor / Chip",
                "type": "text",
                "placeholder": "e.g. Apple M3 Pro, Ryzen 7",
            },
            {
                "key": "ram_gb",
                "label": "Memory (RAM)",
                "type": "text",
                "placeholder": "e.g. 16GB / 32GB",
            },
            {
                "key": "screen_inches",
                "label": "Display Size",
                "type": "text",
                "placeholder": "e.g. 15.6 inch",
            },
        ],
        "subcategories": [
            {"slug": "laptops", "name": "Laptops", "icon_name": "laptop"},
            {"slug": "portable-monitors", "name": "Portable Monitors", "icon_name": "monitor"},
            {"slug": "peripherals-docks", "name": "Keyboards, Mice & Docks", "icon_name": "usb"},
        ],
    },
    {
        "slug": "sports-fitness",
        "name": "Sports & Fitness",
        "description": "Bicycles, cricket & badminton gear, home gym weights, and recovery tools.",
        "icon_name": "activity",
        "image_url": "/images/categories/sports-fitness.jpg",
        "sort_order": 6,
        "attribute_schema": [
            {
                "key": "size",
                "label": "Size / Frame",
                "type": "text",
                "placeholder": 'e.g. M / 27.5" / Standard',
            },
            {
                "key": "skill_level",
                "label": "Level",
                "type": "select",
                "options": ["Beginner", "Intermediate", "Pro / Tournament"],
            },
            {
                "key": "safety_gear_included",
                "label": "Safety Gear Included",
                "type": "select",
                "options": ["Yes", "No"],
            },
        ],
        "subcategories": [
            {"slug": "bicycles", "name": "Bicycles", "icon_name": "bike"},
            {"slug": "cricket-equipment", "name": "Cricket Equipment", "icon_name": "award"},
            {"slug": "badminton-equipment", "name": "Badminton Equipment", "icon_name": "award"},
            {"slug": "gym-equipment", "name": "Gym Equipment", "icon_name": "activity"},
        ],
    },
    {
        "slug": "camping-outdoor",
        "name": "Camping & Outdoor",
        "description": "Dome tents, sleeping bags, trekking packs, camp stoves, and lanterns.",
        "icon_name": "compass",
        "image_url": "/images/categories/camping-outdoor.jpg",
        "sort_order": 7,
        "attribute_schema": [
            {
                "key": "capacity_persons",
                "label": "Capacity (Persons)",
                "type": "number",
                "placeholder": "e.g. 2 or 4",
            },
            {
                "key": "weather_rating",
                "label": "Weather Rating",
                "type": "select",
                "options": ["3-Season", "All-Weather / Rainproof", "Fair Weather"],
            },
            {
                "key": "weight_kg",
                "label": "Packed Weight (kg)",
                "type": "number",
                "placeholder": "e.g. 3.2",
            },
        ],
        "subcategories": [
            {"slug": "tents-shelters", "name": "Tents & Shelters", "icon_name": "home"},
            {"slug": "backpacks-trekking", "name": "Trekking Backpacks", "icon_name": "compass"},
            {"slug": "camp-lighting-cooking", "name": "Lanterns & Camp Stoves", "icon_name": "sun"},
        ],
    },
    {
        "slug": "musical-instruments",
        "name": "Musical Instruments",
        "description": "Guitars, digital pianos, MIDI controllers, amplifiers, and percussion.",
        "icon_name": "music",
        "image_url": "/images/categories/musical-instruments.jpg",
        "sort_order": 8,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand",
                "type": "text",
                "placeholder": "Fender, Yamaha, Roland",
            },
            {
                "key": "case_included",
                "label": "Carry Case Included",
                "type": "select",
                "options": ["Hard Case", "Padded Gig Bag", "None"],
            },
        ],
        "subcategories": [
            {"slug": "guitars-basses", "name": "Guitars & Basses", "icon_name": "music"},
            {"slug": "keyboards-synths", "name": "Keyboards & Synths", "icon_name": "music"},
            {"slug": "amps-pa-systems", "name": "Amps & PA Systems", "icon_name": "volume"},
        ],
    },
    {
        "slug": "tools-diy",
        "name": "Tools & DIY",
        "description": "Cordless drills, sanders, laser levels, ladders, and pressure washers.",
        "icon_name": "wrench",
        "image_url": "/images/categories/tools-diy.jpg",
        "sort_order": 9,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand",
                "type": "text",
                "placeholder": "Bosch, DeWalt, Makita",
            },
            {
                "key": "voltage",
                "label": "Power / Voltage",
                "type": "text",
                "placeholder": "e.g. 18V Cordless / 1400W",
            },
            {
                "key": "bits_accessories",
                "label": "Bits / Blades Included",
                "type": "text",
                "placeholder": "e.g. 24-piece masonry & wood set",
            },
        ],
        "subcategories": [
            {
                "slug": "power-drills-drivers",
                "name": "Power Drills & Drivers",
                "icon_name": "wrench",
            },
            {
                "slug": "measuring-laser-tools",
                "name": "Laser Levels & Measuring",
                "icon_name": "sliders",
            },
            {
                "slug": "cleaning-pressure-washers",
                "name": "Pressure Washers & Ladders",
                "icon_name": "wrench",
            },
        ],
    },
    {
        "slug": "furniture",
        "name": "Furniture",
        "description": "Ergonomic chairs, standing desks, folding tables, and lounge seating.",
        "icon_name": "armchair",
        "image_url": "/images/categories/furniture.jpg",
        "sort_order": 10,
        "attribute_schema": [
            {
                "key": "material",
                "label": "Primary Material",
                "type": "text",
                "placeholder": "Solid oak, mesh, steel",
            },
            {
                "key": "dimensions",
                "label": "Dimensions (cm)",
                "type": "text",
                "placeholder": "e.g. 120 x 60 x 75",
            },
        ],
        "subcategories": [
            {
                "slug": "office-desks-chairs",
                "name": "Desks & Ergonomic Chairs",
                "icon_name": "armchair",
            },
            {
                "slug": "event-seating-tables",
                "name": "Folding Tables & Chairs",
                "icon_name": "armchair",
            },
        ],
    },
    {
        "slug": "home-appliances",
        "name": "Home Appliances",
        "description": "Espresso machines, air purifiers, robot vacuums, and garment steamers.",
        "icon_name": "home",
        "image_url": "/images/categories/home-appliances.jpg",
        "sort_order": 11,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand",
                "type": "text",
                "placeholder": "Dyson, Philips, Breville",
            },
            {"key": "wattage", "label": "Wattage", "type": "text", "placeholder": "e.g. 1500W"},
        ],
        "subcategories": [
            {"slug": "cleaning-floorcare", "name": "Vacuums & Steamers", "icon_name": "home"},
            {"slug": "air-climate", "name": "Air Purifiers & Fans", "icon_name": "wind"},
            {
                "slug": "coffee-specialty",
                "name": "Coffee & Beverage Machines",
                "icon_name": "coffee",
            },
        ],
    },
    {
        "slug": "fashion-accessories",
        "name": "Fashion & Accessories",
        "description": "Designer blazers, evening wear, travel luggage, and statement watches.",
        "icon_name": "shopping-bag",
        "image_url": None,
        "sort_order": 12,
        "attribute_schema": [
            {
                "key": "size",
                "label": "Size",
                "type": "select",
                "options": ["XS", "S", "M", "L", "XL", "Free Size"],
            },
            {
                "key": "dry_cleaned",
                "label": "Dry-Cleaning Policy",
                "type": "select",
                "options": ["Included by Owner", "Return Clean"],
            },
        ],
        "subcategories": [
            {"slug": "formal-tailoring", "name": "Blazers & Suits", "icon_name": "shopping-bag"},
            {"slug": "luggage-bags", "name": "Luggage & Carry-Ons", "icon_name": "briefcase"},
        ],
    },
    {
        "slug": "ethnic-wear",
        "name": "Ethnic Wear",
        "description": "Sherwanis, lehengas, silk sarees, kurtas, and festive accessories.",
        "icon_name": "sparkles",
        "image_url": None,
        "sort_order": 13,
        "attribute_schema": [
            {
                "key": "size",
                "label": "Size / Fit",
                "type": "text",
                "placeholder": "e.g. M / Semi-stitched",
            },
            {
                "key": "occasion",
                "label": "Occasion",
                "type": "select",
                "options": ["Wedding", "Festive", "Sangeet / Cocktail"],
            },
        ],
        "subcategories": [
            {"slug": "bridal-lehengas", "name": "Lehengas & Sarees", "icon_name": "sparkles"},
            {"slug": "sherwanis-kurtas", "name": "Sherwanis & Kurtas", "icon_name": "sparkles"},
        ],
    },
    {
        "slug": "books-education",
        "name": "Books & Education",
        "description": "Textbooks, exam prep kits, drafting boards, and calculators.",
        "icon_name": "book",
        "image_url": None,
        "sort_order": 14,
        "attribute_schema": [
            {
                "key": "edition_year",
                "label": "Edition / Year",
                "type": "text",
                "placeholder": "e.g. 10th Edition (2024)",
            },
            {"key": "language", "label": "Language", "type": "text", "placeholder": "English"},
        ],
        "subcategories": [
            {"slug": "textbooks-reference", "name": "Textbooks & Reference", "icon_name": "book"},
            {
                "slug": "study-calculators-kits",
                "name": "Calculators & Drafting Kits",
                "icon_name": "compass",
            },
        ],
    },
    {
        "slug": "event-party",
        "name": "Event & Party",
        "description": "PA speakers, festoon lights, backdrops, and instant photo printers.",
        "icon_name": "party",
        "image_url": "/images/categories/event-party.jpg",
        "sort_order": 15,
        "attribute_schema": [
            {
                "key": "guest_capacity",
                "label": "Recommended Crowd Size",
                "type": "text",
                "placeholder": "e.g. Up to 50 guests",
            },
            {
                "key": "indoor_outdoor",
                "label": "Usage",
                "type": "select",
                "options": ["Indoor", "Outdoor", "Both"],
            },
        ],
        "subcategories": [
            {"slug": "party-speakers", "name": "Party Speakers & DJ Gear", "icon_name": "volume"},
            {"slug": "decor-lighting", "name": "Decor & Event Lighting", "icon_name": "sparkles"},
        ],
    },
    {
        "slug": "baby-kids",
        "name": "Baby & Kids",
        "description": "Travel strollers, car seats, cribs, baby carriers, and activity gyms.",
        "icon_name": "baby",
        "image_url": None,
        "sort_order": 16,
        "attribute_schema": [
            {
                "key": "age_range",
                "label": "Age Range",
                "type": "text",
                "placeholder": "e.g. 0-3 years",
            },
            {
                "key": "sanitized",
                "label": "Sanitization Confirmed",
                "type": "select",
                "options": ["Sanitized Before Handover"],
            },
        ],
        "subcategories": [
            {
                "slug": "strollers-carriers",
                "name": "Travel Strollers & Carriers",
                "icon_name": "baby",
            },
            {"slug": "car-seats-cribs", "name": "Car Seats & Travel Cribs", "icon_name": "baby"},
        ],
    },
    {
        "slug": "kitchen-catering",
        "name": "Kitchen & Catering",
        "description": "Stand mixers, chafing dishes, induction cooktops, beverage dispensers.",
        "icon_name": "utensils",
        "image_url": None,
        "sort_order": 17,
        "attribute_schema": [
            {
                "key": "capacity_liters",
                "label": "Capacity / Size",
                "type": "text",
                "placeholder": "e.g. 5L / 8-quart",
            },
            {
                "key": "food_grade",
                "label": "Material",
                "type": "text",
                "placeholder": "Stainless steel",
            },
        ],
        "subcategories": [
            {"slug": "baking-prep", "name": "Mixers & Baking Equipment", "icon_name": "utensils"},
            {
                "slug": "buffet-serving",
                "name": "Buffet Warmers & Dispensers",
                "icon_name": "utensils",
            },
        ],
    },
    {
        "slug": "vehicles-accessories",
        "name": "Vehicles & Accessories",
        "description": "Roof racks, bike carriers, jump starters, GPS trackers, and helmet comms.",
        "icon_name": "car",
        "image_url": None,
        "sort_order": 18,
        "attribute_schema": [
            {
                "key": "compatibility",
                "label": "Vehicle Fitment",
                "type": "text",
                "placeholder": "e.g. Universal roof rails / Hatchback",
            },
            {
                "key": "load_limit_kg",
                "label": "Max Load (kg)",
                "type": "number",
                "placeholder": "e.g. 50",
            },
        ],
        "subcategories": [
            {"slug": "roof-racks-carriers", "name": "Roof Boxes & Bike Racks", "icon_name": "car"},
            {
                "slug": "auto-safety-gear",
                "name": "Jump Starters & Helmet Comms",
                "icon_name": "shield",
            },
        ],
    },
    {
        "slug": "other-items",
        "name": "Other Items",
        "description": "Specialty gear, hobby tools, and unique peer-to-peer rentals.",
        "icon_name": "package",
        "image_url": None,
        "sort_order": 19,
        "attribute_schema": [
            {
                "key": "brand",
                "label": "Brand / Make",
                "type": "text",
                "placeholder": "Optional brand",
            },
            {
                "key": "included_items",
                "label": "Included Accessories",
                "type": "text",
                "placeholder": "Carry case, cables, manual",
            },
        ],
        "subcategories": [],
    },
]
