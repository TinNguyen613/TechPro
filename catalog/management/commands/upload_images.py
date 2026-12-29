from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.core.management import BaseCommand, CommandError

from catalog.cloudinary import CloudinaryError, upload
from catalog.models import IMAGE_EXTENSIONS, STATIC_DIR

REQUIRED = ["CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"]


class Command(BaseCommand):
    help = "Tải ảnh của web lên Cloudinary. Chạy lại sẽ ghi đè ảnh cũ, không tạo bản trùng."

    def handle(self, *args, **options):
        missing = [name for name in REQUIRED if not getattr(settings, name)]
        if missing:
            raise CommandError(f"Điền các dòng sau trong file .env trước: {', '.join(missing)}")

        files = [
            path
            for path in sorted((STATIC_DIR / "catalog").rglob("*"))
            if path.suffix.lstrip(".") in IMAGE_EXTENSIONS
        ]
        # One photo first: with a wrong key, stop before sending the rest.
        failed = [error for error in [self._send(files[0])] if error]
        if failed:
            raise CommandError(failed[0])
        with ThreadPoolExecutor(4) as pool:
            failed = [error for error in pool.map(self._send, files[1:]) if error]
        for error in failed:
            self.stderr.write(error)
        if failed:
            raise CommandError(f"{len(failed)}/{len(files)} ảnh chưa tải được, hãy chạy lại lệnh.")
        self.stdout.write(
            self.style.SUCCESS(
                f"Đã tải {len(files)} ảnh lên thư mục {settings.CLOUDINARY_FOLDER}."
            )
        )

    def _send(self, path):
        try:
            upload(path.relative_to(STATIC_DIR).as_posix(), path.read_bytes())
        except CloudinaryError as error:
            return f"{path.name}: {error}"
        return ""
