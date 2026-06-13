import re
import logging

from config import MY_DOMAIN, TARGET_DOMAIN

logger = logging.getLogger("injections")


ANTI_REDIRECT_JS = f"""
(function(){{
    var myDomain = '{MY_DOMAIN}';
    var targetDomain = '{TARGET_DOMAIN}';

    var _location = window.location;
    var locationProxy = new Proxy(_location, {{
        set: function(obj, prop, value) {{
            if (prop === 'href' && typeof value === 'string' && value.indexOf(targetDomain) !== -1) {{
                value = value.replace(targetDomain, myDomain);
            }}
            obj[prop] = value;
            return true;
        }},
        get: function(obj, prop) {{
            var val = obj[prop];
            if (typeof val === 'string' && val.indexOf(targetDomain) !== -1) {{
                val = val.replace(targetDomain, myDomain);
            }}
            return val;
        }}
    }});
    Object.defineProperty(window, 'location', {{
        get: function() {{ return locationProxy; }},
        set: function(value) {{
            if (typeof value === 'string' && value.indexOf(targetDomain) !== -1) {{
                value = value.replace(targetDomain, myDomain);
            }}
            _location.href = value;
        }}
    }});

    var _pushState = history.pushState;
    var _replaceState = history.replaceState;
    history.pushState = function() {{
        if (arguments[2] && typeof arguments[2] === 'string' && arguments[2].indexOf(targetDomain) !== -1) {{
            arguments[2] = arguments[2].replace(targetDomain, myDomain);
        }}
        return _pushState.apply(this, arguments);
    }};
    history.replaceState = function() {{
        if (arguments[2] && typeof arguments[2] === 'string' && arguments[2].indexOf(targetDomain) !== -1) {{
            arguments[2] = arguments[2].replace(targetDomain, myDomain);
        }}
        return _replaceState.apply(this, arguments);
    }};

    var _open = window.open;
    window.open = function(url) {{
        if (url && typeof url === 'string' && url.indexOf(targetDomain) !== -1) {{
            url = url.replace(targetDomain, myDomain);
        }}
        return _open.apply(this, arguments);
    }};
}})();
"""

FETCH_INTERCEPTOR_JS = f"""
(function(){{
    var myDomain = '{MY_DOMAIN}';
    var targetDomain = '{TARGET_DOMAIN}';

    var _fetch = window.fetch;
    window.fetch = function(input, init) {{
        if (typeof input === 'string' && input.indexOf(targetDomain) !== -1) {{
            input = input.replace(targetDomain, myDomain);
        }} else if (input instanceof Request && input.url.indexOf(targetDomain) !== -1) {{
            input = new Request(input.url.replace(targetDomain, myDomain), input);
        }}
        return _fetch(input, init);
    }};

    var _xhrOpen = XMLHttpRequest.prototype.open;
    XMLHttpRequest.prototype.open = function(method, url) {{
        if (url && typeof url === 'string' && url.indexOf(targetDomain) !== -1) {{
            url = url.replace(targetDomain, myDomain);
        }}
        return _xhrOpen.apply(this, arguments);
    }};
}})();
"""

SW_KILLER_JS = """
(function(){
    if ('serviceWorker' in navigator) {
        navigator.serviceWorker.getRegistrations().then(function(registrations) {
            for (var i = 0; i < registrations.length; i++) {
                registrations[i].unregister();
            }
        });
    }
})();
"""

WEBRTC_BLOCKER_JS = """
(function(){
    // Full WebRTC kill
    var noop = function(){};
    Object.defineProperty(window, 'RTCPeerConnection', {
        get: function(){ return noop; },
        set: function(){}
    });
    Object.defineProperty(window, 'webkitRTCPeerConnection', {
        get: function(){ return noop; },
        set: function(){}
    });
    Object.defineProperty(window, 'mozRTCPeerConnection', {
        get: function(){ return noop; },
        set: function(){}
    });
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia = function(){ return Promise.reject(new Error('Blocked')); };
    }
})();
"""


class Injector:
    def __init__(self, block_webrtc: bool = False):
        self.block_webrtc = block_webrtc

    def inject(self, html: str) -> str:
        scripts = [
            ANTI_REDIRECT_JS,
            FETCH_INTERCEPTOR_JS,
            SW_KILLER_JS,
        ]
        if self.block_webrtc:
            scripts.append(WEBRTC_BLOCKER_JS)

        inject_code = "\n".join(f"<script>{s}</script>" for s in scripts)

        if "<head" in html.lower():
            head_close_match = re.search(r"</head>", html, re.IGNORECASE)
            if head_close_match:
                pos = head_close_match.start()
            else:
                pos = 0
            return html[:pos] + inject_code + html[pos:]
        else:
            return inject_code + html


injector = Injector()