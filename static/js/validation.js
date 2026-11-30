/*
 * Client-side form validation for the Campus Workshop Portal.
 * This improves the experience only. Every rule is enforced again on the
 * server by Django forms, so disabling JavaScript never bypasses validation.
 *
 * Forms opt in with the data-validate attribute.
 */
(function () {
  "use strict";

  var MAX_IMAGE_BYTES = 2 * 1024 * 1024;
  var ALLOWED_EXTENSIONS = ["jpg", "jpeg", "png", "webp"];

  function todayISO() {
    var now = new Date();
    var month = String(now.getMonth() + 1).padStart(2, "0");
    var day = String(now.getDate()).padStart(2, "0");
    return now.getFullYear() + "-" + month + "-" + day;
  }

  function feedbackFor(field) {
    var group = field.closest(".field-group");
    return group ? group.querySelector(".js-error") : null;
  }

  function removeServerErrors(field) {
    var group = field.closest(".field-group");
    if (!group) return;
    group.querySelectorAll(".server-error").forEach(function (node) {
      node.remove();
    });
  }

  /* Returns an error message, or "" when the custom rules pass. */
  function customCheck(form, field) {
    var value = field.value;

    if (field.type === "file") {
      if (field.files && field.files.length) {
        var file = field.files[0];
        var extension = file.name.split(".").pop().toLowerCase();
        if (ALLOWED_EXTENSIONS.indexOf(extension) === -1) {
          return "Choose a JPG, JPEG, PNG or WEBP image.";
        }
        if (file.size > MAX_IMAGE_BYTES) {
          return "The image must be 2 MB or smaller.";
        }
      }
      return "";
    }

    if (field.dataset.match) {
      var other = document.getElementById(field.dataset.match);
      if (other && value !== other.value) return "The two passwords do not match.";
    }

    if (field.dataset.noPast === "true" && value && value < todayISO()) {
      return "The session date cannot be in the past.";
    }

    if (field.name === "end_time" && value) {
      var start = form.elements["start_time"];
      if (start && start.value && value <= start.value) {
        return "End time must be later than start time.";
      }
    }

    if (field.name === "seat_limit" && value !== "" && Number(value) < 1) {
      return "Seat limit must be a positive whole number (1 or more).";
    }

    return "";
  }

  function validateField(form, field) {
    field.setCustomValidity("");
    var message = customCheck(form, field);
    if (message) field.setCustomValidity(message);

    var valid = field.validity.valid;
    field.classList.toggle("is-invalid", !valid);

    var feedback = feedbackFor(field);
    if (feedback) feedback.textContent = valid ? "" : field.validationMessage;
    return valid;
  }

  function showPreview(field) {
    if (!field.dataset.preview) return;
    var target = document.querySelector(field.dataset.preview);
    if (!target) return;
    if (field.files && field.files.length && field.validity.valid) {
      target.src = URL.createObjectURL(field.files[0]);
    }
  }

  function initForm(form) {
    // Set from JS so browsers still validate natively if this script fails to load.
    form.noValidate = true;

    var fields = Array.prototype.filter.call(form.elements, function (el) {
      return el.name && el.type !== "hidden" && el.type !== "submit" && el.tagName !== "BUTTON" && el.tagName !== "FIELDSET";
    });

    fields.forEach(function (field) {
      var handler = function () {
        removeServerErrors(field);
        validateField(form, field);
        showPreview(field);

        // Rules that depend on another field.
        if (field.name === "start_time" && form.elements["end_time"] && form.elements["end_time"].value) {
          validateField(form, form.elements["end_time"]);
        }
        if (field.name === "password1" && form.elements["password2"] && form.elements["password2"].value) {
          validateField(form, form.elements["password2"]);
        }
      };
      field.addEventListener("input", handler);
      field.addEventListener("change", handler);
    });

    form.addEventListener("submit", function (event) {
      var firstInvalid = null;
      fields.forEach(function (field) {
        if (!validateField(form, field) && !firstInvalid) firstInvalid = field;
      });
      if (firstInvalid) {
        event.preventDefault();
        firstInvalid.focus();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("form[data-validate]").forEach(initForm);
  });
})();
