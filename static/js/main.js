/**
 * GradHall Library — Vanilla JS interactions and client-side validation.
 * Mirrors server-side rules for ISBN checksums, numeric bounds, message length,
 * and real image avatar/cover uploads.
 */

(function () {
  "use strict";

  const ALLOWED_IMAGE_EXTS = [".jpg", ".jpeg", ".png", ".webp"];
  const ALLOWED_IMAGE_MIMES = ["image/jpeg", "image/png", "image/webp"];
  const MAX_AVATAR_BYTES = 2 * 1024 * 1024; // 2 MB
  const MAX_COVER_BYTES = 5 * 1024 * 1024; // 5 MB

  /* ------------------------------------------------------------------------
     Navbar Mobile Menu & Avatar Dropdown
     ------------------------------------------------------------------------ */
  function initNavigation() {
    const toggle = document.getElementById("nav-toggle");
    const menu = document.getElementById("nav-menu");
    if (toggle && menu) {
      toggle.addEventListener("click", () => {
        const isOpen = menu.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", String(isOpen));
      });
    }

    const dropdowns = document.querySelectorAll("[data-dropdown]");
    dropdowns.forEach((dropdown) => {
      const trigger = dropdown.querySelector("[data-dropdown-trigger]");
      if (!trigger) return;

      trigger.addEventListener("click", (event) => {
        event.stopPropagation();
        const isOpen = dropdown.classList.toggle("is-open");
        trigger.setAttribute("aria-expanded", String(isOpen));
      });
    });

    document.addEventListener("click", () => {
      dropdowns.forEach((dropdown) => {
        dropdown.classList.remove("is-open");
        const trigger = dropdown.querySelector("[data-dropdown-trigger]");
        if (trigger) trigger.setAttribute("aria-expanded", "false");
      });
    });

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        dropdowns.forEach((dropdown) => {
          dropdown.classList.remove("is-open");
          const trigger = dropdown.querySelector("[data-dropdown-trigger]");
          if (trigger) trigger.setAttribute("aria-expanded", "false");
        });
      }
    });
  }

  /* ------------------------------------------------------------------------
     Dismissible Django Messages Alerts
     ------------------------------------------------------------------------ */
  function initAlerts() {
    document.querySelectorAll("[data-alert-close]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const alert = btn.closest("[data-alert]");
        if (alert) alert.remove();
      });
    });
  }

  /* ------------------------------------------------------------------------
     ISBN-10 & ISBN-13 Format + Checksum Validation
     ------------------------------------------------------------------------ */
  function validateIsbnString(value) {
    const raw = (value || "").trim();
    if (!raw) {
      return "ISBN is required.";
    }
    if (!/^[0-9Xx\-\s]+$/.test(raw)) {
      return "ISBN may only contain digits, hyphens, spaces, and a trailing 'X' for ISBN-10.";
    }
    if (raw.startsWith("-") || raw.endsWith("-") || raw.includes("--")) {
      return "ISBN contains misplaced hyphens.";
    }

    const cleaned = raw.replace(/[\s\-]+/g, "").toUpperCase();
    if (cleaned.length === 10) {
      if (!/^\d{9}[\dX]$/.test(cleaned)) {
        return "Invalid ISBN-10 format.";
      }
      let sum = 0;
      for (let i = 0; i < 10; i += 1) {
        const digit = cleaned[i] === "X" ? 10 : Number(cleaned[i]);
        sum += (10 - i) * digit;
      }
      if (sum % 11 !== 0) {
        return "Invalid ISBN-10 checksum. Please double-check the digits.";
      }
      return "";
    }

    if (cleaned.length === 13) {
      if (!/^\d{13}$/.test(cleaned) || !(cleaned.startsWith("978") || cleaned.startsWith("979"))) {
        return "Invalid ISBN-13 format. Must be 13 digits starting with 978 or 979.";
      }
      let sum = 0;
      for (let i = 0; i < 13; i += 1) {
        const weight = i % 2 === 0 ? 1 : 3;
        sum += weight * Number(cleaned[i]);
      }
      if (sum % 10 !== 0) {
        return "Invalid ISBN-13 checksum. Please double-check the digits.";
      }
      return "";
    }

    return "ISBN must be 10 digits (ISBN-10) or 13 digits (ISBN-13); hyphens are allowed.";
  }

  /* ------------------------------------------------------------------------
     Inline Field Error Helpers
     ------------------------------------------------------------------------ */
  function setFieldError(input, message) {
    const group = input.closest(".form-group");
    const errEl = document.querySelector(`[data-error-for="${input.id}"]`);
    if (message) {
      input.classList.add("is-invalid");
      if (group) group.classList.add("has-error");
      if (errEl) errEl.textContent = message;
      input.setAttribute("aria-invalid", "true");
    } else {
      input.classList.remove("is-invalid");
      if (group) group.classList.remove("has-error");
      if (errEl) errEl.textContent = "";
      input.removeAttribute("aria-invalid");
    }
  }

  function validateInput(input) {
    // Required non-empty (stripped)
    if (input.hasAttribute("data-validate-required")) {
      if (!input.value || !input.value.trim()) {
        const msg = input.getAttribute("data-validate-required") || "This field is required.";
        setFieldError(input, msg);
        return false;
      }
    }

    // ISBN checksum
    if (input.hasAttribute("data-validate-isbn")) {
      const isbnErr = validateIsbnString(input.value);
      setFieldError(input, isbnErr);
      return !isbnErr;
    }

    // Numeric range (edition 1..50, copies 1..20)
    if (input.hasAttribute("data-validate-range")) {
      const [minVal, maxVal] = input.getAttribute("data-validate-range").split(",").map(Number);
      const raw = input.value.trim();
      const num = Number(raw);
      if (!raw || !Number.isInteger(num) || num < minVal || num > maxVal) {
        setFieldError(input, `Please enter a whole number between ${minVal} and ${maxVal}.`);
        return false;
      }
    }

    // Min length (stripped) for inquiry message
    if (input.hasAttribute("data-validate-minlength")) {
      const minLen = Number(input.getAttribute("data-validate-minlength"));
      const trimmedLen = (input.value || "").trim().length;
      if (trimmedLen < minLen) {
        setFieldError(input, `Please enter at least ${minLen} characters (currently ${trimmedLen}).`);
        return false;
      }
    }

    // Image file inputs (avatar / cover)
    if (input.dataset.imageInvalid === "true") {
      return false;
    }

    setFieldError(input, "");
    return true;
  }

  /* ------------------------------------------------------------------------
     Client-Side Image Validation & Live Preview (Avatar & Book Cover)
     ------------------------------------------------------------------------ */
  function attachImageValidator(input, maxBytes, previewId) {
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      input.dataset.imageInvalid = "false";
      if (!file) {
        setFieldError(input, "");
        return;
      }

      const lowerName = file.name.toLowerCase();
      const hasValidExt = ALLOWED_IMAGE_EXTS.some((ext) => lowerName.endsWith(ext));
      if (!hasValidExt || (file.type && !ALLOWED_IMAGE_MIMES.includes(file.type))) {
        input.dataset.imageInvalid = "true";
        setFieldError(input, "Only JPG, JPEG, PNG, or WEBP images are allowed.");
        return;
      }

      if (file.size > maxBytes) {
        const limitMb = Math.round(maxBytes / (1024 * 1024));
        input.dataset.imageInvalid = "true";
        setFieldError(input, `Image file must be ${limitMb} MB or smaller.`);
        return;
      }

      // Verify the file actually decodes as a real image in the browser
      const reader = new FileReader();
      reader.onload = (evt) => {
        const img = new Image();
        img.onload = () => {
          input.dataset.imageInvalid = "false";
          setFieldError(input, "");
          if (previewId) {
            const previewEl = document.getElementById(previewId);
            if (previewEl) previewEl.src = evt.target.result;
          }
        };
        img.onerror = () => {
          input.dataset.imageInvalid = "true";
          setFieldError(input, "Selected file is corrupted or not a valid image.");
        };
        img.src = evt.target.result;
      };
      reader.readAsDataURL(file);
    });
  }

  /* ------------------------------------------------------------------------
     Wire Form Validation & Character Counters
     ------------------------------------------------------------------------ */
  function initFormValidation() {
    document.querySelectorAll("[data-validate-avatar]").forEach((input) => {
      attachImageValidator(input, MAX_AVATAR_BYTES, "avatar-preview");
    });

    document.querySelectorAll("[data-validate-cover]").forEach((input) => {
      attachImageValidator(input, MAX_COVER_BYTES, null);
    });

    document.querySelectorAll("[data-char-counter]").forEach((counter) => {
      const targetId = counter.getAttribute("data-char-counter");
      const textarea = document.getElementById(targetId);
      if (!textarea) return;

      const updateCounter = () => {
        const len = textarea.value.trim().length;
        counter.textContent = `${len} / 10+ chars`;
        counter.classList.toggle("is-valid", len >= 10);
      };
      textarea.addEventListener("input", updateCounter);
      updateCounter();
    });

    document.querySelectorAll("[data-validate-form]").forEach((form) => {
      const fields = form.querySelectorAll(
        "[data-validate-required], [data-validate-isbn], [data-validate-range], [data-validate-minlength], [data-validate-avatar], [data-validate-cover]"
      );

      fields.forEach((field) => {
        field.addEventListener("blur", () => validateInput(field));
        field.addEventListener("input", () => {
          if (field.classList.contains("is-invalid")) {
            validateInput(field);
          }
        });
      });

      form.addEventListener("submit", (event) => {
        let allValid = true;
        let firstInvalid = null;

        fields.forEach((field) => {
          const ok = validateInput(field);
          if (!ok) {
            allValid = false;
            if (!firstInvalid) firstInvalid = field;
          }
        });

        if (!allValid) {
          event.preventDefault();
          if (firstInvalid) firstInvalid.focus();
        }
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initNavigation();
    initAlerts();
    initFormValidation();
  });
})();
