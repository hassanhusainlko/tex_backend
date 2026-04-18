from djoser import email


# Custom Activation Email
class CustomActivationEmail(email.ActivationEmail):
    template_name = "emails/activation_email.html"  # path to your template
    print("CustomActivationEmail initialized")
    def get_context_data(self):
        print("Generating context data for activation email")
        context = super().get_context_data()
        context["custom_message"] = "Welcome! Please activate your account."
        print("Context data generated:", context)
        return context


# Custom Password Reset Email
class CustomPasswordResetEmail(email.PasswordResetEmail):
    template_name = "emails/password_reset.html"

    def get_context_data(self):
        context = super().get_context_data()
        context["support_email"] = "hassan.sociospace@gmail.com"
        return context


# Custom Password Changed Confirmation Email
class CustomPasswordChangedEmail(email.PasswordChangedConfirmationEmail):
    template_name = "emails/password_changed.html"

    def get_context_data(self):
        context = super().get_context_data()
        context["footer_note"] = "If this wasn't you, contact support immediately."
        return context
