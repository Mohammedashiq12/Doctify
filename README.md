# Doctify – Doctor-Patient Interaction Platform



Doctify is a doctor-patient interaction platform designed to simplify clinical communication and medical record management. It combines multilingual voice processing with AI-assisted medical information extraction to help doctors manage consultations and coordinate patient care.



The platform supports separate workflows for doctors, reception staff, pharmacy staff, and laboratory staff through a role-based interface.



## Features



- **Multilingual voice consultation:** Accepts spoken patient information in supported Indian languages.

- **Speech-to-text processing:** Uses Sarvam AI to convert recorded consultation audio into text.

- **Language translation:** Translates supported regional-language transcripts into English for further processing.

- **AI-assisted medical extraction:** Uses Groq to extract structured clinical information, including symptoms, possible diagnoses, prescriptions, and recommended laboratory tests.

- **Doctor review:** Allows doctors to review and manage AI-generated consultation information.

- **Patient management:** Supports patient registration, records, status tracking, and billing.

- **Role-based workflows:** Provides separate access and operations for doctors, reception, pharmacy, and laboratory staff.

- **Prescription management:** Supports prescription approval, rejection, and pharmacy updates.

- **Laboratory management:** Allows laboratory staff to update test results.



## Supported Languages



The AI pipeline includes support for:



- Hindi

- Kannada

- Tamil

- Telugu

- Malayalam



Language processing capabilities depend on the configured Sarvam AI services.



## Technology Stack



| Component | Technologies |

|---|---|

| Frontend | React 19, JavaScript, CSS |

| Backend | Python, FastAPI |

| Database | SQLite, SQLAlchemy |

| Speech Recognition | Sarvam AI |

| Translation | Sarvam AI |

| AI Processing | Groq API |

| Authentication | JWT |

| Password Security | Argon2 |

| Testing | Pytest |



## System Workflow



1\. A doctor records a patient consultation through the frontend.

2\. The backend sends the audio for speech-to-text processing using Sarvam AI.

3\. If required, the transcript is translated into English.

4\. The transcript is processed using Groq to extract structured medical information.

5\. The doctor reviews the generated information and manages the consultation record.

6\. Approved prescriptions and laboratory requests can be handled through their respective role-based workflows.



**Note:** AI-generated medical information is intended to assist the doctor. It should be reviewed by a qualified medical professional before being used for clinical decisions.



## Application Roles



| Role | Responsibilities |

|---|---|

| Doctor | Conduct consultations, review AI-generated information, manage medical records and prescriptions |

| Reception | Register patients, manage patient information, billing and urgency |

| Pharmacy | Handle prescription dispensing and pharmacy updates |

| Laboratory | Manage laboratory requests and update test results |



The backend uses JWT authentication and role-based authorization to restrict access to protected operations.



## Project Structure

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


## Getting Started



### Prerequisites



- Python 3.11 or later

- Node.js 18 or later

- npm

- Git

- Required Sarvam AI and Groq API credentials



### Installation



For complete installation instructions, environment configuration, and instructions to run the frontend and backend, refer to:



**\[LOCAL_SETUP.md](LOCAL_SETUP.md)**



The setup guide covers:



- Python virtual environment creation

- Backend dependency installation

- Environment variable configuration

- Frontend dependency installation

- Running the backend and frontend locally



## Running Tests



From the project root, activate your Python virtual environment and run:



```powershell

python -m pytest .\\backend\\tests\\test_local_setup.py -v

```



This runs the local setup and backend validation test suite.



## Security Notes



- API credentials must be configured locally in `backend/.env`.

- Use `backend/.env.example` as a template. Never commit actual API keys or secrets.

- The backend uses JWT authentication and role-based access control.

- Passwords are stored using Argon2 hashing.

- Do not commit real patient records, database files, or other sensitive information.



## Project Documentation



- \[Local Setup Guide](LOCAL_SETUP.md) – Installation and execution instructions.

- \[Project Requirements and Implementation Log](memory/PRD.md) – Project requirements and development history.



---



**Doctify** – Improving doctor-patient communication through multilingual voice processing and AI-assisted clinical workflows.




