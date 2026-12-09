(() => {
    // A link to this page can carry any text as the code. Show and copy it only
    // if it is made of the characters of a URL-safe or base64 token, which
    // leaves out the spaces, line breaks and shell operators of a command.
    // See: https://datatracker.ietf.org/doc/html/rfc3986#section-2.3
    // See: https://datatracker.ietf.org/doc/html/rfc4648#section-4
    const AUTH_CODE_PATTERN = /^[A-Za-z0-9._~+/=-]+$/;

    // Take the code out of the address bar and this tab's history as soon as
    // this script runs, before the rest of the page loads.
    const AUTH_CODE = new URLSearchParams(window.location.search).get("code");
    if (AUTH_CODE !== null) {
        try {
            const url = new URL(window.location.href);
            url.search = "";
            window.history.replaceState(null, "", url);
        } catch (err) {
            // Opaque origins (such as local file:// pages) disallow replaceState.
        }
    }

    function onloadoauthcode() {
        const copyButton = document.querySelector('.copy');
        if (AUTH_CODE === null || !AUTH_CODE_PATTERN.test(AUTH_CODE)) {
            if (copyButton) {
                copyButton.disabled = true;
            }
            return;
        }

        document.querySelector('.auth-code').textContent = AUTH_CODE;

        setupCopyButton(copyButton, AUTH_CODE);
    }

    function setupCopyButton(button, text) {
        button.addEventListener('click', () => {
            navigator.clipboard.writeText(text);
            button.textContent = "Verification Code Copied";
            setTimeout(() => {
                // Remove the aria-live label so that when the
                // button text changes back to "Copy", it is
                // not read out.
                button.removeAttribute("aria-live");
                button.textContent = "Copy";
            }, 1000);

            // Re-Add the aria-live attribute to enable speech for
            // when button text changes next time.
            setTimeout(() => {
                button.setAttribute("aria-live", "assertive");
            }, 2000);
        });
    }

    window.onloadoauthcode = onloadoauthcode;
})();
