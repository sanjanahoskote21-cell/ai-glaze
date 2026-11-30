# AI-GLAZE 🏠✨
### AI-Powered Architectural Planning, Interior Design, Material Recommendation & Budget Optimization Platform

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Ultralytics-00FFFF?style=for-the-badge&logo=yolo&logoColor=black)](https://github.com/ultralytics/ultralytics)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)

> **Department of Artificial Intelligence & Machine Learning**  
> **MVJ College of Engineering, Bangalore**  
> **Affiliated to Visvesvaraya Technological University (VTU)**  
> **Project Guide:** Prof. Ankita Mishra

---

## 📌 Executive Summary

Traditional residential planning and interior renovation in India suffer from opaque contractor pricing, disconnected vendor ecosystems and rigid 2D blueprints.

**AI-GLAZE** addresses these challenges by combining spatial computer vision, generative redesign, furniture detection, product recommendations and localized cost engineering into one platform.

Users can upload room or furniture images, explore interior redesigns, discover visually similar products, compare budget-friendly alternatives and generate Bills of Quantities (BoQ) in Indian Rupees (₹).

---

## 🏗️ System Architecture

The end-to-end architecture integrates:

1. User Interface
2. Computer Vision Engine
3. AI Interior Redesign Engine
4. Product Catalog Manager
5. Visual Search Engine
6. Cost Engineering Engine
7. FastAPI Backend

![System Architecture](proposed_system_updated.png)

---

## 🌟 Key Technical Innovations

### 1. Spatial Perception & Structural Locking

- Depth Anything V2 estimation.
- Canny structural edge detection.
- Preservation of walls, doors and windows.
- Room dimension and surface-area estimation.

### 2. Hybrid Generative Redesign Engine

- Offline architectural synthesis.
- Cloud GPU diffusion integration.
- Material and texture replacement.
- Localized inpainting for flooring, marble and furniture surfaces.

### 3. YOLOv8 Object Detection & Interactive Pins

- YOLOv8n furniture detection.
- Detection of couches, chairs, tables and other objects.
- Normalized spatial coordinates.
- Interactive product replacement pins.

### 4. Cost Engine & BoQ Generator

- Material cost estimation.
- 0/1 Knapsack budget optimization.
- Indian market pricing.
- GST and labor calculations.
- Exportable Bills of Quantities.

---

## 📸 Visual Pipeline Showcase

| Input Image | Depth Heatmap | Structural Edges |
|---|---|---|
| ![Original Room](real_room.jpeg) | ![Depth Heatmap](depth_heatmap.png) | ![Structural Edges](structural_edges.png) |

| YOLO Detection | Style Redesign | Material Inpainting |
|---|---|---|
| ![YOLO Detection](detected_objects.png) | ![Redesign](redesign_output.png) | ![Inpainting](inpaint_output.png) |

---

## 🛍️ Product Catalog & Supplier Management

AI-GLAZE includes an Indian-market product catalog with INR pricing.

### Catalog Categories

- Furniture
- Flooring
- Paint
- Lighting
- Beds
- Tables

### Product Information

- Product ID
- Product name
- Category
- Budget tier
- Price in INR
- Unit of measurement
- Supplier information
- Product image
- Product URL

### Budget Tiers

- Budget
- Mid-range
- Luxury

The catalog supports product filtering, supplier lookup and budget-friendly product recommendations.

---

## 🔍 Visual Product Search

AI-GLAZE uses Google's SigLIP vision transformer to identify visually similar products.

### Technical Implementation

| Component | Technology |
|---|---|
| Vision Model | Google SigLIP |
| Model | google/siglip-base-patch16-224 |
| Embedding Dimension | 768 |
| Vector Storage | SQLite |
| Similarity Method | Cosine Similarity |
| Fallback Storage | NumPy NPZ and JSON |
| Image Processing | Pillow (PIL) |

### Features

- Upload furniture or decor images.
- Search visually similar products.
- Filter by category.
- Filter by budget tier.
- Find cheaper alternatives.
- Compare product prices.
- Display supplier information.

---

## 📁 Project Structure

```text
AI-GLAZE/
│
├── app.py
├── ui_dashboard.py
├── vision_engine.py
├── cost_engine.py
├── auth_manager.py
│
├── backend/
│   ├── main.py
│   └── ui.html
│
├── catalog_manager.py
│
├── catalog_manager/
│   ├── __init__.py
│   ├── catalog_manager.py
│   ├── build_index.py
│   ├── test_catalog.py
│   ├── collect_data.py
│   ├── DATA_COLLECTION_GUIDE.md
│   ├── requirements.txt
│   │
│   ├── data/
│   │   ├── catalog.csv
│   │   ├── import_template.csv
│   │   └── images/
│   │
│   └── models/
│       ├── catalog.db
│       ├── catalog_index.npz
│       └── catalog_metadata.json
│
├── real_room.jpeg
├── users.db
├── proposed_system_updated.png
├── requirements.txt
├── .gitignore
└── README.md
```

---

## 👥 Team & Responsibilities

| Name | USN | Role & Primary Ownership |
|---|---|---|
| K M Sanjana | 1MJ24AI024 | System Architecture, Computer Vision & AI |
| Akshata A Kalmud | 1MJ24AI005 | Interactive UI & 2D Floorplan |
| Anjana R | 1MJ24AI008 | Product Catalog & Visual Search |
| C Yuvashree | 1MJ24AI014 | Cost Engineering, BoQ & Reporting |

---

## 🚀 Installation & Setup

### Prerequisites

- Python 3.10 or higher
- Git
- VS Code (recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/sanjanahoskote21-cell/ai-glaze.git

cd ai-glaze
```

### 2. Create Virtual Environment

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 4. Run the Streamlit Application

```powershell
streamlit run ui_dashboard.py
```

---

## 🌐 Visual Search Studio

### 1. Start FastAPI Server

```powershell
.\.venv\Scripts\uvicorn.exe backend.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Open the Application

http://127.0.0.1:8000/

### 3. API Documentation

http://127.0.0.1:8000/docs

### Available Features

- Upload furniture images.
- View visually similar products.
- See product prices in INR.
- Explore product recommendations.
- Find cheaper alternatives.

---

## 🧪 Catalog Testing

Run the catalog test script:

```powershell
.\.venv\Scripts\python.exe catalog_manager\test_catalog.py
```

Test using a specific furniture image:

```powershell
.\.venv\Scripts\python.exe catalog_manager\test_catalog.py --image "real_room.jpeg" --category sofa --top_k 3
```

---

## 🔄 Rebuild the Product Vector Index

After adding or updating products and images, rebuild the index:

```powershell
.\.venv\Scripts\python.exe catalog_manager\build_index.py
```

This generates the updated product vector database and metadata.

---

## 🛠️ Technology Stack

| Category | Technology |
|---|---|
| Programming Language | Python |
| Frontend | Streamlit, HTML5, CSS3, JavaScript |
| Backend | FastAPI |
| API Server | Uvicorn |
| Computer Vision | OpenCV |
| Object Detection | YOLOv8n |
| Vision Transformer | Google SigLIP |
| Model | google/siglip-base-patch16-224 |
| Embedding Dimension | 768 |
| Database | SQLite |
| Vector Search | Cosine Similarity |
| Image Processing | Pillow (PIL), Lanczos |
| Numerical Computing | NumPy |
| Data Processing | Pandas |

---

## 🔐 Demo Credentials

If the built-in demo authentication is enabled:

- **Architect Mode:** `architect_demo` / `demo123`
- **Homeowner Mode:** `homeowner_demo` / `demo123`

---

## 📜 Academic Affiliation

Developed as a Major Capstone Project at **MVJ College of Engineering, Bangalore**, affiliated with **Visvesvaraya Technological University (VTU)**, Karnataka, India.

---