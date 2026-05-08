// ZIP code formatting: allow only digits and hyphens
document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('input[name="origin_zip"], input[name="dest_zip"]').forEach(input => {
    input.addEventListener('input', () => {
      input.value = input.value.replace(/[^\d-]/g, '').slice(0, 10);
    });
  });

  // Restrict numeric fields to positive integers
  document.querySelectorAll('input[type="number"]').forEach(input => {
    input.addEventListener('input', () => {
      if (parseInt(input.value) < 1) input.value = '';
    });
  });
});
