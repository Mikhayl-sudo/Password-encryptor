import base64
import hashlib
import os
import string

# ====== CONFIG ======
FOLDER = "Khusus enkripsi memet"
SALT = b"AmelSalt"  # dipakai untuk obfuscate master key (tetap konstan supaya bisa deobfuscate)

# ====== HELPERS ======
def color(text, code):
    return f"\033[{code}m{text}\033[0m"

def derive_key(password: str) -> bytes:
    return hashlib.sha256(password.encode()).digest()

def encrypt(text: str, password: str) -> str:
    key = derive_key(password)
    data = text.encode("utf-8")
    encrypted = bytes([b ^ key[i % len(key)] for i, b in enumerate(data)])
    return base64.urlsafe_b64encode(encrypted).decode("ascii")

def decrypt(token: str, password: str) -> str:
    key = derive_key(password)
    try:
        data = base64.urlsafe_b64decode(token.encode("ascii"))
        decrypted = bytes([b ^ key[i % len(key)] for i, b in enumerate(data)])
        return decrypted.decode("utf-8")
    except Exception:
        return None

def obfuscate_key(master_key: str, salt: bytes = SALT) -> str:
    b = master_key.encode("utf-8")
    ob = bytes([b[i] ^ salt[i % len(salt)] for i in range(len(b))])
    return base64.b64encode(ob).decode("ascii")  # simpan aman sebagai base64

def deobfuscate_key(obf_b64: str, salt: bytes = SALT) -> str:
    ob = base64.b64decode(obf_b64.encode("ascii"))
    orig = bytes([ob[i] ^ salt[i % len(salt)] for i in range(len(ob))])
    return orig.decode("utf-8")

def is_hex_sha256(s: str) -> bool:
    s = s.strip()
    return len(s) == 64 and all(c in string.hexdigits for c in s)

def calc_prefix_similarity(correct: str, attempt: str) -> float:
    if not correct:
        return 0.0
    match_len = 0
    for c1, c2 in zip(correct, attempt):
        if c1 == c2:
            match_len += 1
        else:
            break
    return (match_len / len(correct)) * 100

def ensure_folder(folder_name):
    if not os.path.exists(folder_name):
        os.makedirs(folder_name)

def list_files(folder_name):
    files = sorted(os.listdir(folder_name))
    if not files:
        print(color("Tidak ada file password di folder.", "33"))
        return []
    print(color(f"\nDaftar file di folder '{folder_name}':", "36"))
    for i, f in enumerate(files, 1):
        print(f"{i}. {f}")
    return files

# ====== CORE ======
def generate_encrypted_file():
    ensure_folder(FOLDER)
    print("\n" + "=" * 60)
    print(color("GENERATE PASSWORD TERENKRIPSI", "33"))
    print("=" * 60 + "\n")

    password_to_save = input("Masukkan password yang mau dienkripsi dan disimpan: ")
    master_key = input("Masukkan master key untuk enkripsi file: ")

    encrypted_pw = encrypt(password_to_save, master_key)
    master_hash = hashlib.sha256(master_key.encode("utf-8")).hexdigest()
    obf_b64 = obfuscate_key(master_key)

    file_name = input("Nama file untuk menyimpan password (misal: password.dat): ").strip()
    if not file_name:
        print(color("❌ Nama file tidak boleh kosong!", "31"))
        return

    full_path = os.path.join(FOLDER, file_name)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(encrypted_pw + "\n")
        f.write(master_hash + "\n")
        f.write(obf_b64 + "\n")

    print(color(f"\n✅ Password berhasil dienkripsi dan disimpan di file: {full_path}\n", "32"))

def open_encrypted_file():
    ensure_folder(FOLDER)
    print("\n" + "=" * 60)
    print(color("BUKA PASSWORD DARI FILE TERENKRIPSI", "33"))
    print("=" * 60 + "\n")

    files = list_files(FOLDER)
    if not files:
        return

    # pilih berdasarkan nomor
    try:
        choice = input("\nPilih nomor file yang ingin dibuka: ").strip()
        idx = int(choice) - 1
        file_name = files[idx]
    except Exception:
        print(color("❌ Pilihan tidak valid!", "31"))
        return

    full_path = os.path.join(FOLDER, file_name)
    try:
        with open(full_path, "r", encoding="utf-8") as f:
            lines = [ln.rstrip("\n") for ln in f.readlines() if ln.strip() != ""]
    except Exception as e:
        print(color(f"❌ Gagal baca file: {e}", "31"))
        return

    # fallback compatibility:
    # - len(lines) == 1 : old format (only encrypted pw)
    # - len(lines) == 2 : could be (encrypted, raw master_key) OR (encrypted, master_hash)
    # - len(lines) >=3  : new format (encrypted, master_hash, obf_b64)
    encrypted_pw = None
    correct_master_key = None
    correct_hash = None
    has_clue_support = False

    if len(lines) == 0:
        print(color("❌ File kosong / tidak valid!", "31"))
        return

    if len(lines) == 1:
        # old single-line format: only encrypted
        encrypted_pw = lines[0].strip()
        print(color("⚠ File terdeteksi format lama (hanya encrypted). Clue tidak tersedia.", "33"))
    elif len(lines) == 2:
        encrypted_pw = lines[0].strip()
        second = lines[1].strip()
        if is_hex_sha256(second):
            correct_hash = second
            print(color("⚠ File format lama (hanya hash tersedia). Clue tidak tersedia.", "33"))
        else:
            # second line likely raw master key (insecure old version) -> we can use it for clue
            correct_master_key = second
            has_clue_support = True
            print(color("⚠ File format lama dengan master key tersimpan (untuk kompatibilitas). Clue aktif.", "33"))
    else:
        # new format
        encrypted_pw = lines[0].strip()
        maybe_hash = lines[1].strip()
        maybe_obf = lines[2].strip()
        if is_hex_sha256(maybe_hash):
            correct_hash = maybe_hash
        else:
            # fallback: if second isn't hex, assume it's hash missing -> set None
            correct_hash = None
        # try decode obfuscated key (base64)
        try:
            correct_master_key = deobfuscate_key(maybe_obf)
            has_clue_support = True
        except Exception:
            # if decode fails, assume maybe raw master key (less safe)
            correct_master_key = maybe_obf
            has_clue_support = True

    # now interactively ask for master key attempts
    print("\nMasukkan master key untuk membuka password:")
    while True:
        attempt_key = input("> ")

        # if we have a correct_hash, use hash comparison (most secure)
        if correct_hash is not None:
            attempt_hash = hashlib.sha256(attempt_key.encode("utf-8")).hexdigest()
            if attempt_hash == correct_hash:
                original_password = decrypt(encrypted_pw, attempt_key)
                print("\n" + "-" * 60)
                print(color("✅ Master key benar!", "32"))
                print(color("Password asli:", "36"), color(original_password, "33"))
                print("-" * 60 + "\n")
                break
            else:
                if has_clue_support and correct_master_key:
                    sim = calc_prefix_similarity(correct_master_key, attempt_key)
                    print(color(f"❌ Master key salah! Kecocokan (prefix): {sim:.1f}% | Panjang master key: {len(correct_master_key)}", "31"))
                else:
                    print(color("❌ Master key salah! (tidak ada clue untuk file ini)", "31"))
        else:
            # no hash: compare directly (older/insecure file), but we can still provide clue if master key available
            if correct_master_key is not None:
                if attempt_key == correct_master_key:
                    original_password = decrypt(encrypted_pw, attempt_key)
                    print("\n" + "-" * 60)
                    print(color("✅ Master key benar!", "32"))
                    print(color("Password asli:", "36"), color(original_password, "33"))
                    print("-" * 60 + "\n")
                    break
                else:
                    sim = calc_prefix_similarity(correct_master_key, attempt_key)
                    print(color(f"❌ Master key salah! Kecocokan (prefix): {sim:.1f}% | Panjang master key: {len(correct_master_key)}", "31"))
            else:
                # impossible to check, prompt user but no clue
                original_password = decrypt(encrypted_pw, attempt_key)
                if original_password is not None:
                    print("\n" + "-" * 60)
                    print(color("✅ Master key benar!", "32"))
                    print(color("Password asli:", "36"), color(original_password, "33"))
                    print("-" * 60 + "\n")
                    break
                else:
                    print(color("❌ Master key salah! (tidak ada clue untuk file ini)", "31"))

# ====== MAIN ======
def main():
    ensure_folder(FOLDER)
    print("=" * 60)
    print(color("PASSWORD FILE GENERATOR & DECRYPTOR", "36"))
    print("=" * 60)
    print("1. Generate file password terenkripsi")
    print("2. Buka password dari file terenkripsi")
    choice = input("Pilih mode (1/2): ").strip()

    if choice == "1":
        generate_encrypted_file()
    elif choice == "2":
        open_encrypted_file()
    else:
        print(color("❌ Pilihan tidak valid!", "31"))

if __name__ == "__main__":
    main()