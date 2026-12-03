<div align="center">

# 🏡 AI-GLAZE
### *Plan it. Design it. Source it. Budget it!*

**AI-Powered Architectural Planning, Interior Synthesis, Indian Product Sourcing & GST Budget Optimization**

[![Python](https://img.shields.io/badge/Python-3.10+-1B4332?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Studio_UI-2D6A4F?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![YOLOv8](https://img.shields.io/badge/YOLOv8-Furniture_AI-0F766E?style=for-the-badge&logo=yolo&logoColor=white)](https://github.com/ultralytics/ultralytics)
[![SigLIP](https://img.shields.io/badge/SigLIP-Visual_Search-1E3A8A?style=for-the-badge)](https://huggingface.co/google/siglip-base-patch16-224)
[![OpenCV](https://img.shields.io/badge/OpenCV-Depth_%26_Edges-334155?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)

*Department of Artificial Intelligence & Machine Learning — MVJ College of Engineering, Bangalore (VTU)*  
*Project Guide: **Prof. Ankita Mishra***

</div>

---

## 💡 What is AI-GLAZE?

Home planning and interior renovation usually require juggling separate drafting tools, design moodboards, furniture stores, and contractor spreadsheets.  
**AI-GLAZE** brings everything into **one guided platform tailored for India** — supporting **Vastu Shastra**, **BBMP/NBC municipal setbacks**, **local Bangalore suppliers**, and **itemized Bills of Quantities (INR ₹ + 18% GST)**.

---

## ✨ Core Features (How the App Works)

After signing in (or clicking a 1-click Demo Portal), users land on a **Features Hub** and open any workspace individually:

| # | Feature | What It Does | Techniques Used |
| :-: | :--- | :--- | :--- |
| 1 | **📐 Plot-to-Floorplan & Vastu CAD** | Enter plot width/length, road facing (`N/E/S/W`), and room wishlist to generate a 2D CAD blueprint with a Vastu score. | BBMP/NBC setback math, Vastu quadrant mapping, Matplotlib CAD renderer |
| 2 | **🔬 AI Vision & Spatial HUD** | Upload any room photo to view depth maps, locked wall/window edges, and estimated room area (`sq.ft`). | **Depth Anything V2**, **Canny Edge Detection**, perspective scaling |
| 3 | **🛋️ Room Redesign & Material Swap** | Restyle full rooms or swap only the floor/wall finish (*Carrara Marble, Kajaria Tiles, Action TESA Oak, Asian Paints Royale*). | Geometry-locked tone synthesis, **GrabCut** & bilateral surface inpainting |
| 4 | **🛒 Furniture Detection & Indian Sourcing** | Detect furniture in room photos, match them to 22 verified Indian SKUs, and find cheaper visually similar alternatives. | **YOLOv8n** (`yolov8n.pt`), **Google SigLIP** cosine similarity + SQLite vector store |
| 5 | **📄 Contractor BoQ & Budget Advisor** | Generate an itemized INR cost sheet (18% GST), city-climate notes, budget cut advice, and downloadable HTML report. | Deterministic BoQ pricing engine, IS-code rationale, Budget Trade-Off Advisor |
| 6 | **📁 My Saved Portfolio** | Save generated floorplans, room concepts, and cost estimates per user account. | **SQLite (`users.db`)** role-based auth & project history |

---

## 📸 Visual Pipeline Showcase

| Input Room Photo | Depth Anything Heatmap | Structural Edge Wireframe |
| :---: | :---: | :---: |
| ![Original Room](real_room.jpeg) | ![Depth Heatmap](depth_heatmap.png) | ![Structural Edges](structural_edges.png) |

| YOLOv8 Furniture Pins | Style Synthesis | Localized Floor/Wall Inpaint |
| :---: | :---: | :---: |
| ![YOLO Detection](detected_objects.png) | ![Redesign](redesign_output.png) | ![Inpaint](inpaint_output.png) |

---

## 🚀 Quick Start (Run Locally in 3 Steps)

```bash
# 1. Clone the repository
git clone https://github.com/sanjanahoskote21-cell/ai-glaze.git
cd ai-glaze

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the app
streamlit run ui_dashboard.py
```

Open **`http://localhost:8501`** in your browser and use the **1-Click Demo Buttons** on the login screen (or sign in manually):
- **Architect Portal:** `architect_demo` / `demo123`
- **Homeowner Portal:** `homeowner_demo` / `demo123`

---

## 📂 Project Structure

```plaintext
ai-glaze/
├── ui_dashboard.py             # Main Streamlit web app (Login -> Features Hub -> Feature Pages)
├── layout_generator.py         # Pillar 1: Municipal setbacks, Vastu layout & 2D CAD blueprints
├── vision_engine.py            # Pillar 2: Depth Anything V2, Canny edges, Redesign, Inpaint & YOLOv8
├── catalog_manager.py          # Pillar 3: High-level catalog & budget-tier helper functions
├── catalog_manager/            # Pillar 3: SigLIP vector index (catalog.db), catalog.csv & product images
├── cost_engine.py              # Pillar 4: INR BoQ calculator (18% GST) & HTML report exporter
├── reasoning_engine.py         # Pillar 6: Material/climate rationale & Budget Trade-Off Advisor
├── auth_manager.py             # SQLite authentication (Architect/Homeowner) & saved portfolio
├── contractor_boq_report.html  # Generated contractor specification sheet
└── requirements.txt            # Python dependencies
```

---

## 👥 Team & Credits

| Name | USN | Ownership |
| :--- | :--- | :--- |
| **K M Sanjana** | `1MJ24AI024` | **Project Lead & Computer Vision Lead** — System architecture, Depth/Canny/Inpainting/YOLOv8 (`vision_engine.py`) |
| **Akshata A Kalmud** | `1MJ24AI005` | **Frontend & Spatial Layout Lead** — Interactive UI & 2D Plot-to-Floorplan Vastu CAD (`layout_generator.py`) |
| **C Yuvashree** | `1MJ24AI014` | **Data & Visual Search Lead** — Indian SKU catalog (`catalog.csv`) & SigLIP visual retrieval (`catalog_manager/`) |
| **Anjana R** | `1MJ24AI008` | **Cost Engineering & AI Reasoning Lead** — GST BoQ engine (`cost_engine.py`) & Budget Advisor (`reasoning_engine.py`) |

<div align="center">

*Built with ❤️ at MVJ College of Engineering, Bangalore*

</div>
