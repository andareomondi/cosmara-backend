import bcrypt
from django.contrib.auth.hashers import BasePasswordHasher, mask_hash

PREFIX = "supabase_bcrypt"


class SupabaseBcryptHasher(BasePasswordHasher):
    """Verifies bcrypt hashes exported from Supabase Auth (auth.users.encrypted_password).

    Imported hashes are stored as "supabase_bcrypt$<raw bcrypt string>". A successful login
    makes Django re-hash the password with the default hasher (needs_upgrade returns True).
    This hasher never creates new hashes.
    """

    algorithm = PREFIX

    def verify(self, password, encoded):
        raw = encoded.split("$", 1)[1]
        try:
            return bcrypt.checkpw(password.encode("utf-8"), raw.encode("utf-8"))
        except ValueError:
            return False

    def encode(self, password, salt, iterations=None):
        raise NotImplementedError("SupabaseBcryptHasher only verifies imported hashes.")

    def safe_summary(self, encoded):
        return {"algorithm": self.algorithm, "hash": mask_hash(encoded.split("$", 1)[1])}

    def needs_upgrade(self, encoded, *args, **kwargs):
        return True


def import_supabase_hash(raw_bcrypt):
    """Turn a raw bcrypt string from Supabase into a value Django can store and verify."""
    return f"{PREFIX}${raw_bcrypt}"
