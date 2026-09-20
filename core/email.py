from djoser import email


class CustomActivationEmail(email.ActivationEmail):
    template_name = "emails/activation_email.html"

    def get_context_data(self):
        context = super().get_context_data()
        print("=== Activation Email Context ===")
        print("uid:", context.get("uid"))
        print("token:", context.get("token"))
        print("url:", context.get("url"))
        print("domain:", context.get("domain"))
        print("protocol:", context.get("protocol"))
        print("site_name:", context.get("site_name"))
        print("user:", context.get("user"))
        return context


class CustomPasswordResetEmail(email.PasswordResetEmail):
    template_name = "emails/password_reset.html"

    def get_context_data(self):
        context = super().get_context_data()
        print("=== Password Reset Email Context ===")
        print("uid:", context.get("uid"))
        print("token:", context.get("token"))
        print("url:", context.get("url"))
        print("domain:", context.get("domain"))
        print("protocol:", context.get("protocol"))
        print("site_name:", context.get("site_name"))
        print("user:", context.get("user"))
        return context


class CustomPasswordChangedEmail(email.PasswordChangedConfirmationEmail):
    template_name = "emails/password_changed.html"

    def get_context_data(self):
        context = super().get_context_data()
        print("=== Password Changed Email Context ===")
        print("site_name:", context.get("site_name"))
        print("user:", context.get("user"))
        return context
