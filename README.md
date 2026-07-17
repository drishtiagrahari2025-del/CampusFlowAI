CampusFlow AI - Rejection Message Feature

Replace these files:
1. app/junior/routes.py -> junior_routes.py
2. app/superintendent/routes.py -> superintendent_routes.py
3. app/dean/routes.py -> dean_routes.py
4. app/templates/junior/review_application.html -> junior_review_application.html
5. app/templates/superintendent/review_application.html -> superintendent_review_application.html
6. app/templates/dean/review_application.html -> dean_review_application.html
7. app/templates/student/application_details.html -> application_details.html

No database migration is required because Review.student_message and the Notification model already exist.

After replacing the files, stop Flask and run: python run.py
