from djoser import email

# NOTE: never log or print the email context. It contains the uid/token pair
# that lets anyone activate the account or reset its password.


class CustomActivationEmail(email.ActivationEmail):
    template_name = "emails/activation_email.html"


class CustomPasswordResetEmail(email.PasswordResetEmail):
    template_name = "emails/password_reset.html"


class CustomPasswordChangedEmail(email.PasswordChangedConfirmationEmail):
    template_name = "emails/password_changed.html"
