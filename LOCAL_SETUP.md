# Doctify — Local Setup Guide



Doctify is a doctor-patient interaction platform with multilingual voice consultation, AI-assisted medical record generation, and role-based portals for doctors, reception staff, pharmacy staff, and laboratory staff.



This guide explains how to configure and run the project locally on Windows.



## 1. Prerequisites



Install the following:



- Python 3.11 or later

- Node.js 18 or later (includes npm)

- Git

- API credentials for Groq and Sarvam AI



An active internet connection is required for the external AI services.



## 2. Clone the Repository



After the project is published on GitHub, clone it using:



```bash

git clone <your-repository-url>

cd DocProject

```



Replace the repository URL and folder name with the actual values.



## 3. Backend Setup



Open a terminal in the project root.



### Create a virtual environment



**Windows PowerShell:**



```powershell

python -m venv .venv

```



Activate it:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



### Install backend dependencies



```powershell

pip install -r .\\backend\\requirements.txt

```



### Configure environment variables



Create your local environment file from the example:



```powershell

Copy-Item .\\backend\\.env.example .\\backend\\.env

```



Open `backend/.env` and replace the placeholders with your own credentials:



```env

DOCTIFY_SECRET_KEY=your_secure_random_secret

SARVAM_API_KEY=your_sarvam_api_key

GROQ_API_KEY=your_groq_api_key

```



**Important:**



- Use a secure, randomly generated JWT secret of at least 40 characters.

- Add your actual Sarvam AI and Groq API keys.

- Never commit `backend/.env` or share its contents publicly.

- The `.env.example` file contains placeholders only.



### Start the backend



From the project root:



```powershell

cd backend

python -m uvicorn server:app --reload --host 127.0.0.1 --port 8001

```



Backend address:



http://localhost:8001



Health check:



http://localhost:8001/api/health



Keep this terminal running while using the application.



## 4. Frontend Setup



Open a second terminal in the project root.



Navigate to the frontend directory:



```powershell

cd frontend

```



Install dependencies:



```powershell

npm install

```



### Configure the backend URL (optional)



The frontend uses `http://localhost:8001` by default.



If you need to configure a different backend address, create a `.env` file inside the `frontend` directory:



```env

REACT_APP_BACKEND_URL=http://localhost:8001

```



### Start the frontend



```powershell

npm start

```



Frontend address:



http://localhost:3000



Keep both frontend and backend terminals running while using Doctify.



## 5. AI Pipeline



Doctify uses external AI services for its consultation workflow.



- **Sarvam AI:** Speech-to-text transcription and language translation.

- **Groq:** AI-assisted extraction of structured medical information from consultation transcripts.

- **Medical glossary:** Helps interpret commonly used Indian medical terms and expressions.



### Supported languages



The AI pipeline includes support for:



- Hindi

- Kannada

- Tamil

- Telugu

- Malayalam



Language processing capabilities depend on the configured AI services.



Valid Sarvam AI and Groq API credentials are required for the corresponding features.



## 6. Running Tests



Activate the Python virtual environment from the project root.



Run the local backend setup and validation tests:



```powershell

python -m pytest .\\backend\\tests\\test_local_setup.py -v

```



This command runs the local setup and validation test suite.



## 7. Project Structure



DocProject/
│
├── ai-pipeline/
│   ├── ai_pipeline_connector.py
│   ├── glossary.py
│   └── pipeline.py
│
├── backend/
│   ├── tests/
│   ├── .env.example
│   ├── database.py
│   ├── model.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── server.py
│
├── frontend/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── package-lock.json
│
├── memory/
│   └── PRD.md
│
├── .gitignore
├── LOCAL_SETUP.md
└── README.md


## 8. Common Issues



### Backend cannot connect to AI services



- Verify that your Groq and Sarvam API keys are valid.

- Check that the credentials are correctly configured in `backend/.env`.

- Check your internet connection.

- Ensure that the required AI service is available.



### Microphone permission denied



- Allow microphone access in your browser.

- Use localhost for local development.

- Check your browser's microphone permissions.



### Backend connection errors



- Make sure the backend is running on port 8001.

- Verify the `REACT_APP_BACKEND_URL` setting if you configured it.

- Check that both frontend and backend terminals are running.



### Dependency installation problems



- Ensure Python and Node.js are installed correctly.

- Activate the Python virtual environment before installing or running backend dependencies.

- Use `pip install -r .\\backend\\requirements.txt` from the project root.

- Run `npm install` inside the frontend directory.



### Authentication or login problems



- Verify that `DOCTIFY_SECRET_KEY` is configured in `backend/.env`.

- Make sure the secret meets the minimum length requirement.

- Restart the backend after changing environment variables.



## 9. Security Notes



- Never commit `.env` files, API keys, JWT secrets, database files, or private patient information.

- Keep `backend/.env` local to your development environment.

- Use `backend/.env.example` as the configuration template.

- The backend uses JWT authentication and role-based authorization.

- Passwords are stored using Argon2 hashing.

- AI-generated medical information should be reviewed by a qualified medical professional before being used for clinical decisions.



---



**Doctify** — Improving doctor-patient communication through multilingual voice processing and AI-assisted clinical workflows.




