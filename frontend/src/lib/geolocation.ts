export function getGeolocationSupportError(): string | null {
  if (typeof window === "undefined" || typeof navigator === "undefined") {
    return "Lokasi perangkat hanya dapat diakses dari browser.";
  }
  if (!window.isSecureContext) {
    return "Akses lokasi memerlukan HTTPS atau localhost. Buka situs melalui koneksi aman.";
  }
  if (!navigator.geolocation) {
    return "Browser ini tidak mendukung lokasi perangkat. Gunakan Chrome atau Edge versi terbaru.";
  }
  return null;
}

export function getGeolocationErrorMessage(error: GeolocationPositionError): string {
  if (error.code === error.PERMISSION_DENIED) {
    return "Izin lokasi ditolak. Izinkan lokasi untuk situs ini di pengaturan browser dan aktifkan Location services Windows.";
  }
  if (error.code === error.POSITION_UNAVAILABLE) {
    return "Perangkat belum mendapatkan lokasi. Aktifkan Location services Windows, izinkan akses lokasi untuk aplikasi desktop, dan sambungkan Wi-Fi.";
  }
  if (error.code === error.TIMEOUT) {
    return "Lokasi belum tersedia; browser akan terus mencoba. Laptop tanpa GPS dapat memakai lokasi berbasis Wi-Fi dengan akurasi terbatas.";
  }
  return "Gagal membaca lokasi perangkat. Periksa izin browser dan layanan lokasi perangkat.";
}
