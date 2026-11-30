CKD AI - Dashboard Update
=========================

WHAT'S NEW
----------
- Patient dashboard after patient login.
- Admin dashboard after admin login.
- Screening history saved to SQLite for each signed-in patient.
- Patient history includes previous SHAP explanation details when available.
- Admin analytics: registered users, patients, admins, total screenings,
  CKD / NOT CKD model output counts, and a seven-day activity chart.
- The root URL opens the public landing page when signed out and routes
  authenticated users to their role-specific dashboard.
- Existing XGBoost model, screening form, result page, and authentication
  files are retained.

WINDOWS / VS CODE RUN STEPS
---------------------------
1. Extract this ZIP file.
2. Open the extracted CKD_AI_Redesigned folder in VS Code.
3. Open Terminal > New Terminal.
4. Install dependencies (first run only):

   python -m pip install -r requirements.txt

5. Start the Flask server:

   python backend/app.py

6. Open this address in your browser:

   http://127.0.0.1:5001

LOGIN / ROLES
-------------
- Existing patient accounts sign in and open the Patient Dashboard.
- Existing admin accounts sign in and open the Admin Dashboard.
- If you do not have an admin account, stop the server and run:

   python backend/app.py --create-admin

  Follow the prompts, then start the server again with `python backend/app.py`.

DATABASE
--------
The backend creates the `screenings` table automatically in
backend/users.db when the app starts. Each prediction is linked to the
currently signed-in patient. Patients can only retrieve their own history.
Admin analytics show aggregate counts and user account information.

IMPORTANT
---------
This is an educational screening application, not a diagnostic system.
Model outputs and SHAP explanations are not medical diagnoses or medical
advice. Users should consult qualified healthcare professionals.

VALIDATION
----------
The updated Python file passed Python syntax compilation and the dashboard
JavaScript files passed Node syntax checks. A full Flask runtime test was
not performed in this environment because Flask / Flask-CORS are not
installed here. Run the app on your Windows computer after installing the
requirements to complete runtime verification.
