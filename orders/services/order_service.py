def handle_preview_upload(order):
    order.status = "preview_submitted"
    order.save(update_fields=["status"])