import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.utils.deconstruct import deconstructible

# Documents, LaTeX sources, images and data files clients actually send.
# Deliberately excludes anything a browser would execute or render as a page
# (html, htm, svg, js, xml, php...), to prevent stored XSS via /media.
ALLOWED_UPLOAD_EXTENSIONS = [
    # documents
    "pdf", "doc", "docx", "odt", "rtf", "txt", "md", "ppt", "pptx",
    # latex
    "tex", "bib", "cls", "sty", "bst", "bbl",
    # images
    "png", "jpg", "jpeg", "gif", "eps", "tif", "tiff", "webp",
    # data
    "csv", "tsv", "xls", "xlsx", "ods", "sav", "dta", "sas7bdat", "rds", "rdata",
    "sql", "json",
    # archives
    "zip", "rar", "7z", "tar", "gz",
]

validate_upload_extension = FileExtensionValidator(allowed_extensions=ALLOWED_UPLOAD_EXTENSIONS)


@deconstructible
class MaxFileSizeValidator:
    def __call__(self, value):
        limit_mb = getattr(settings, "MAX_UPLOAD_SIZE_MB", 25)
        if value.size > limit_mb * 1024 * 1024:
            raise ValidationError(f"File too large. Maximum size is {limit_mb} MB.")

    def __eq__(self, other):
        return isinstance(other, MaxFileSizeValidator)


validate_upload_size = MaxFileSizeValidator()

UPLOAD_VALIDATORS = [validate_upload_extension, validate_upload_size]


def safe_extension(filename):
    """Lower-cased extension from a client-supplied filename, or 'bin'."""
    ext = os.path.splitext(filename)[1].lstrip(".").lower()
    return ext if ext in ALLOWED_UPLOAD_EXTENSIONS else "bin"
