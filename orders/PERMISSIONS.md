# Orders App — Permissions Reference

## Permission Classes

| Class | Location | Purpose |
|---|---|---|
| `IsAuthenticated` | DRF built-in | User must be logged in |
| `IsOwnerOrAdmin` | `orders/permissions.py` | Object-level: owner or admin only |
| `IsPlatformAdmin` | `orders/permissions.py` | Admin-only endpoints |

> **"Admin" means a superuser or a member of the Django group named `admin`.**
> Plain `is_staff` (e.g. team members who log into the Django admin panel) does
> **not** grant admin power in the API. Team members work through the admin
> panel, which limits them to their assigned orders.

**Applied to `OrderViewSet`:** `[IsAuthenticated, IsOwnerOrAdmin]`

This means:
1. User must be authenticated (token required)
2. For detail actions (GET, PUT, PATCH, DELETE, custom actions), user must be the order owner OR an admin
3. For list/create actions, queryset filtering ensures clients only see their own orders

---

## How It Works

### List (`GET /orders/orders/`)
- **Client:** `get_queryset()` filters to `user=request.user` → sees only own orders
- **Admin:** `get_queryset()` returns all orders

### Detail/Actions (`GET/PUT/PATCH/DELETE /orders/orders/<pk>/`)
- `get_object()` uses `get_queryset()` → raises 404 if order not in queryset
- `IsOwnerOrAdmin.has_object_permission()` → raises 403 if not owner and not admin

---

## Endpoint Permissions

### Order CRUD

| Endpoint | Method | Client | Admin | Extra Check |
|---|---|---|---|---|
| `POST /orders/orders/create-with-details/` | Create | ✅ | ✅ | — (plain `POST /orders/orders/` returns 405) |
| `GET /orders/orders/` | List | ✅ (own) | ✅ (all) | Queryset filter |
| `GET /orders/orders/<pk>/` | Retrieve | ✅ (own) | ✅ | `IsOwnerOrAdmin` |
| `PUT/PATCH /orders/orders/<pk>/` | Update | ✅ (own) | ✅ | `is_editable_by_client` |
| `DELETE /orders/orders/<pk>/` | Delete | ❌ | ✅ | Admin-only |

### Order Actions

| Endpoint | Method | Client | Admin | Extra Check |
|---|---|---|---|---|
| `PATCH /orders/orders/<pk>/set-price/` | set_price | ❌ | ✅ | Admin-only + `pending_quote` status |
| `POST /orders/orders/<pk>/apply-coupon/` | apply_coupon | ✅ (own) | ✅ | Status: `pending_quote` or `awaiting_token_payment` |
| `POST /orders/orders/<pk>/remove-coupon/` | remove_coupon | ✅ (own) | ✅ | Coupon applied + status `pending_quote`/`awaiting_token_payment` |
| `POST /orders/orders/<pk>/upload-file/` | upload_file | ✅ (own) | ✅ | `is_editable_by_client` + file type check |
| `POST /orders/orders/<pk>/request-revision/` | request_revision | ✅ (own) | ✅ | Status: `preview_submitted` |
| `POST /orders/orders/<pk>/approve-preview/` | approve_preview | ✅ (own) | ✅ | Status: `preview_submitted` |
| `GET /orders/orders/<pk>/status-history/` | status_history | ✅ (own) | ✅ | — |
| `GET /orders/orders/<pk>/download-file/<file_id>/` | download_file | ✅ (own) | ✅ | File must belong to order; `final` files only once `payment_status=paid` |

---

## File Upload Permissions

| `file_type` | Client | Admin |
|---|---|---|
| `client_main_file` | ✅ | ✅ |
| `client_supporting_file` | ✅ | ✅ |
| `client_figure` | ✅ | ✅ |
| `client_template` | ✅ | ✅ |
| `preview` | ❌ | ✅ |
| `revision` | ❌ | ✅ |
| `final` | ❌ | ✅ |

**Additional:** Client blocked if `is_editable_by_client=False`

---

## Coupon Endpoints

| Endpoint | Method | Client | Admin |
|---|---|---|---|
| `POST /coupons/validate/` | Validate | ✅ | ✅ |
| `GET /coupons/my-coupons/` | List | ✅ | — |
| `GET /coupons/<code>/` | Detail | ✅ (public or own coupons) | ✅ (public or own) |
| `POST /coupons/create/` | Create | ❌ | ✅ |

---

## Payment Endpoints

| Endpoint | Method | Client | Admin |
|---|---|---|---|
| `POST /payments/create/<order_id>/` | Create | ✅ (own only) | ❌ (owner only) |
| `POST /payments/webhook/` | Webhook | — | — (signature verified) |

---

## Permission Flow Diagram

```
Request → IsAuthenticated? → No → 401
                           → Yes → IsOwnerOrAdmin? → No → 403
                                                → Yes → Action-specific checks → Execute
```
