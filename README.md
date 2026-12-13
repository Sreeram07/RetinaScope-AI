# RetinaScope AI: Diabetic Retinopathy Screening Support App

RetinaScope AI is a web-based diabetic retinopathy (DR) screening-support application that analyzes retinal fundus images along with clinical details.

The application provides:
- Diabetic Retinopathy grading from 0 to 4.
- Prediction confidence.
- Grad-CAM heatmap visualization.
- Clinical-factor visualization.
- PDF screening reports.
- Customer registration and login.
- Patient scan history.
- Customer dashboard.
- Separate administrator login and dashboard.
- User and scan monitoring for administrators.
- MongoDB Atlas database integration.

**Note:** RetinaScope AI is an academic screening-support prototype, not a certified medical device. Its predictions must not replace professional medical diagnosis.

## 1. Requirements

- Python 3.10 or compatible project-supported version.
- Visual Studio Code (recommended).
- Git.
- MongoDB Atlas account.
- Trained model files.

## 2. Clone the Repository

```bash
git clone https://github.com/Sreeram07/RetinaScope-AI.git
cd RetinaScope-AI
```

If the repository is private, request collaborator access from the repository owner first.

## 3. Create a Virtual Environment

Windows:

```powershell
python -m venv venv
```

Activate it:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## 4. Install Dependencies

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install the project dependencies:

```bash
pip install -r requirements.txt
```

## 5. Configure MongoDB Atlas

1. Create a MongoDB Atlas account.
2. Create or obtain access to a MongoDB cluster.
3. Create a database user.
4. Configure the network access rules for your development environment.
5. Copy your MongoDB connection string.

Create a `.env` file in the project root:

```env
MONGODB_URI=your_mongodb_connection_string
MONGODB_DATABASE=retinascope
JWT_SECRET=your_own_secret_key
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
```

Replace the placeholder values with your own configuration.

**Important:** Never upload `.env` or share database credentials publicly.

## 6. Add the Trained Model Files

Create or use the existing `weights/` directory.

Add the following files:

```text
weights/
├── multimodal.pt
├── image_only.pt
└── scaler.pkl
```

The trained model weights must be obtained separately from the project owner.

Without the required model files, prediction functionality may not work correctly.

## 7. Initialize the Database and Admin Account

Initialize MongoDB collections and indexes:

```bash
python mongo_db.py
```

Create the administrator account:

```bash
python create_admin.py
```

Follow the script's prompts to configure the admin credentials.

## 8. Run the Application

Start the FastAPI server:

```bash
python -m uvicorn app:app --reload
```

Open the application:

- **Customer application:** http://127.0.0.1:8000
- **Admin dashboard:** http://127.0.0.1:8000/admin
- **API documentation:** http://127.0.0.1:8000/docs

## 9. Project Structure

```text
RetinaScope-AI/
│
├── app.py
├── auth.py
├── create_admin.py
├── mongo_db.py
├── service.py
├── report.py
├── predict.py
├── model.py
├── dataset.py
├── common.py
├── demo.py
├── requirements.txt
│
├── static/
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   ├── auth.js
│   ├── home.js
│   ├── admin.html
│   ├── admin.css
│   └── admin.js
│
├── weights/
│   ├── multimodal.pt
│   ├── image_only.pt
│   └── scaler.pkl
│
├── data/
│
├── .env
└── README.md
```

## 10. Database

RetinaScope AI uses MongoDB Atlas.

The application uses the following collections:

| Collection | Purpose |
|---|---|
| users | Stores customer and administrator accounts |
| records | Stores screening records and prediction details |
| activity_logs | Stores user and administrator activity |

Customer scan history is associated with the logged-in customer. Administrators can monitor users and screening records through the admin dashboard.

Uploaded images and heatmaps are stored in the application's local data directories.

## 11. Important Project Notes

- The clinical branch was trained using placeholder clinical values because the APTOS dataset does not contain clinical information.
- Clinical-factor visualizations should therefore be interpreted with this limitation in mind.
- Reported model performance from the original project experiments:
  - Image-only accuracy: 0.80, QWK: 0.87.
  - Multimodal accuracy: 0.75, QWK: 0.85.
- These experimental results are not a guarantee of real-world clinical performance.
- Use fictional patient details when demonstrating the application.
- Keep model weights and database credentials private.

## 12. Security Notes

- Never commit `.env` files.
- Do not upload patient information or private medical images to GitHub.
- Create separate test database credentials when sharing the project.
- Share trained model weights through a private file-sharing method.
- Use secure HTTPS and production security settings before public deployment.

---

**Project:** RetinaScope AI  
**Purpose:** Diabetic Retinopathy Screening Support  
**Backend:** Python, FastAPI  
**Database:** MongoDB Atlas  
**Frontend:** HTML, CSS, JavaScript  
**Version Control:** Git and GitHub