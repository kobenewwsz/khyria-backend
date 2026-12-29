
#!/usr/bin/env python3
# checker.py — KHYRIA Nocturne. GoogleChecker, InstagramChecker, Hi2Checker,
# TelegmailChecker. Lazy TL / IG token refresh so the same code runs on
# Railway, Render, Vercel, or localhost.

import os, re, time, random, uuid, json, base64, secrets, threading
from datetime import datetime
from typing import Any

import requests
from user_agent import generate_user_agent

# ── shared TL state ────────────────────────────────────────────────────────────
_TL_LOCK = threading.Lock()
_TL_CACHE = {"tl": None, "host": None, "at": 0.0}
_TL_TTL = 60 * 30  # refresh TL every 30 min


def _tl_ready() -> bool:
    return bool(_TL_CACHE["tl"] and _TL_CACHE["host"])


# ──────────────────────────────────────────────────────────────────────────────
class GoogleChecker:
    def __init__(self):
        self.yy = "azertyuiopmlkjhgfdsqwxcvbn"

    def _generate_ua(self):
        return generate_user_agent()

    def _refresh_tl_once(self) -> bool:
        """Mint a TL token via the signup validatepersonal flow, falling back to
        the batchexecute path. Returns True on success."""
        try:
            n1 = "".join(random.choice(self.yy) for _ in range(random.randrange(6, 9)))
            n2 = "".join(random.choice(self.yy) for _ in range(random.randrange(3, 9)))
            host = "".join(random.choice(self.yy) for _ in range(random.randrange(15, 30)))

            headers = {
                "accept": "*/*",
                "accept-language": "ar-IQ,ar;q=0.9,en-IQ;q=0.8,en;q=0.7,en-US;q=0.6",
                "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
                "google-accounts-xsrf": "1",
                "sec-ch-ua": '"Not)A;Brand";v="24", "Chromium";v="116"',
                "sec-ch-ua-mobile": "?1",
                "sec-ch-ua-platform": '"Android"',
                "user-agent": self._generate_ua(),
            }
            res1 = requests.get(
                "https://accounts.google.com/signin/v2/usernamerecovery?flowName=GlifWebSignIn&flowEntry=ServiceLogin&hl=en-GB",
                headers=headers, timeout=15,
            )
            tok = re.search(
                r'data-initial-setup-data="%.@.null,null,null,null,null,null,null,null,null,&quot;(.*?)&quot;,null,null,null,&quot;(.*?)&',
                res1.text,
            )
            if tok:
                tl = tok.group(2)
                cookies = {"__Host-GAPS": host}
                headers2 = {
                    "authority": "accounts.google.com",
                    "accept": "*/*",
                    "accept-language": "en-US,en;q=0.9",
                    "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
                    "google-accounts-xsrf": "1",
                    "origin": "https://accounts.google.com",
                    "referer": "https://accounts.google.com/signup/v2/createaccount?service=mail&continue=https%3A%2F%2Fmail.google.com%2Fmail%2Fu%2F0%2F&parent_directed=true&theme=mn&ddm=0&flowName=GlifWebSignIn&flowEntry=SignUp",
                    "user-agent": self._generate_ua(),
                }
                data = {
                    "f.req": f'["{tl}","{n1}","{n2}","{n1}","{n2}",0,0,null,null,"web-glif-signup",0,null,1,[],1]',
                    "deviceinfo": '[null,null,null,null,null,"NL",null,null,null,"GlifWebSignIn",null,[],null,null,null,null,2,null,0,1,"",null,null,2,2]',
                }
                r = requests.post(
                    "https://accounts.google.com/_/signup/validatepersonaldetails",
                    cookies=cookies, headers=headers2, data=data, timeout=15,
                )
                if '",null,"' in r.text:
                    tl = r.text.split('",null,"')[1].split('"')[0]
                host = r.cookies.get("__Host-GAPS", host)
                _TL_CACHE.update({"tl": tl, "host": host, "at": time.time()})
                return True
        except Exception:
            pass

        try:
            headers = {
                "accept": "*/*",
                "accept-language": "en",
                "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
                "origin": "https://accounts.google.com",
                "referer": "https://accounts.google.com/",
                "user-agent": self._generate_ua(),
                "x-goog-ext-278367001-jspb": '["GlifWebSignIn"]',
                "x-same-domain": "1",
                "sec-ch-ua": '"Google Chrome";v="149", "Chromium";v="149", "Not)A;Brand";v="24"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
            }
            params = {"rpcids": "NHJMOd", "source-path": "/lifecycle/steps/signup/username", "hl": "en"}
            fake = "".join(random.choices("abcdefghijklmnopqrstuvwxyz1234567890.", k=random.randint(16, 26)))
            data = (
                "f.req=%5B%5B%5B%22NHJMOd%22%2C%22%5B%5C%22"
                + fake
                + "%5C%22%2C0%2C0%2C1%2C%5Bnull%2Cnull%2Cnull%2Cnull%2C1%2C17359%5D%2C0%2C40%5D%22%2Cnull%2C%22generic%22%5D%5D%5D"
            )
            r = requests.post(
                "https://accounts.google.com/lifecycle/_/AccountLifecyclePlatformSignupUi/data/batchexecute",
                params=params, headers=headers, data=data, timeout=15,
            )
            m = re.search(r'"TL:([^"]+)"', r.text)
            if m:
                tl = m.group(1)
                host = "".join(random.choices("abcdefghijklmnopqrstuvwxyz", k=random.randint(15, 30)))
                _TL_CACHE.update({"tl": tl, "host": host, "at": time.time()})
                return True
        except Exception:
            pass
        return False

    def ensure_tl(self, attempts: int = 3) -> bool:
        with _TL_LOCK:
            fresh = _tl_ready() and (time.time() - _TL_CACHE["at"] < _TL_TTL)
            if fresh:
                return True
            for _ in range(attempts):
                if self._refresh_tl_once():
                    return True
                time.sleep(random.uniform(1.0, 2.5))
            return False

    def check_availability(self, email: str) -> str:
        if not self.ensure_tl():
            return "bad"
        if "@" in email:
            email = email.split("@")[0]
        tl, host = _TL_CACHE["tl"], _TL_CACHE["host"]
        cookies = {"__Host-GAPS": host}
        headers = {
            "authority": "accounts.google.com",
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/x-www-form-urlencoded;charset=UTF-8",
            "google-accounts-xsrf": "1",
            "origin": "https://accounts.google.com",
            "referer": f"https://accounts.google.com/signup/v2/createusername?service=mail&continue=https%3A%2F%2Fmail.google.com%2Fmail%2Fu%2F0%2F&parent_directed=true&theme=mn&ddm=0&flowName=GlifWebSignIn&flowEntry=SignUp&TL={tl}",
            "user-agent": generate_user_agent(),
        }
        params = {"TL": tl}
        data = (
            "continue=https%3A%2F%2Fmail.google.com%2Fmail%2Fu%2F0%2F"
            "&ddm=0&flowEntry=SignUp&service=mail&theme=mn"
            f"&f.req=%5B%22TL%3A{tl}%22%2C%22{email}%22%2C0%2C0%2C1%2Cnull%2C0%2C5167%5D"
            "&azt=AFoagUUtRlvV928oS9O7F6eeI4dCO2r1ig%3A1712322460888"
            "&cookiesDisabled=false"
            "&deviceinfo=%5Bnull%2Cnull%2Cnull%2Cnull%2Cnull%2C%22NL%22%2Cnull%2Cnull%2Cnull%2C%22GlifWebSignIn%22%2Cnull%2C%5B%5D%2Cnull%2Cnull%2Cnull%2Cnull%2C2%2Cnull%2C0%2C1%2C%22%22%2Cnull%2Cnull%2C2%2C2%5D"
            "&gmscoreversion=undefined&flowName=GlifWebSignIn&"
        )
        try:
            r = requests.post(
                "https://accounts.google.com/_/signup/usernameavailability",
                params=params, cookies=cookies, headers=headers, data=data, timeout=10,
            )
            if '"gf.uar",1' in r.text:
                return "good"
            if '"er",null,null,null,null,400' in r.text:
                # stale token — refresh and retry once
                _TL_CACHE["at"] = 0
                if self.ensure_tl():
                    return self.check_availability(email)
            return "bad"
        except Exception:
            return "bad"


# ──────────────────────────────────────────────────────────────────────────────
class InstagramChecker:
    def __init__(self):
        self.session = requests.Session()
        self.csrf = None
        self.lsd = None
        self.doc_id = "26672929172408668"
        self.lock = threading.Lock()

    def _ensure_tokens(self) -> bool:
        with self.lock:
            if self.csrf and self.lsd:
                return True
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
                "x-ig-app-id": "936619743392459",
                "x-bloks-version-id": "f0fd53409d7667526e529854656fe20159af8b76db89f40c333e593b51a2ce10",
                "origin": "https://www.instagram.com",
                "referer": "https://www.instagram.com/",
            }
            r = self.session.get("https://www.instagram.com/", headers=headers, timeout=20)
            if r.status_code == 200:
                csrf = r.cookies.get("csrftoken", "")
                m = re.search(r'"LSD",\[\],\{"token":"([^"]+)"\}', r.text)
                lsd = m.group(1) if m else None
                if csrf and lsd:
                    with self.lock:
                        self.csrf, self.lsd = csrf, lsd
                    return True
        except Exception:
            pass
        return False

    def check_email(self, email: str) -> bool:
        url = "https://i.instagram.com/api/v1/bloks/async_action/com.bloks.www.caa.ar.search.async/"
        device = "android-" + "".join(random.choices("abcdef0123456789", k=16))
        family = str(uuid.uuid4())
        android = "android-" + "".join(random.choices("abcdef0123456789", k=16))
        waterfall = str(uuid.uuid4())
        params = {
            "client_input_params": {
                "aac": json.dumps({
                    "aac_init_timestamp": int(time.time()),
                    "aacjid": str(uuid.uuid4()),
                    "aaccs": secrets.token_urlsafe(32),
                }),
                "flash_call_permissions_status": {
                    "READ_PHONE_STATE": "PERMANENTLY_DENIED",
                    "READ_CALL_LOG": "DENIED",
                    "ANSWER_PHONE_CALLS": "DENIED",
                },
                "was_headers_prefill_available": 0,
                "network_bssid": None,
                "sfdid": "",
                "fetched_email_token_list": {},
                "search_query": email,
                "auth_secure_device_id": "",
                "ig_oauth_token": [],
                "cloud_trust_token": None,
                "was_headers_prefill_used": 0,
                "sso_accounts_auth_data": [],
                "encrypted_msisdn": "",
                "device_network_info": None,
                "text_input_id": "akyuf0:61",
                "zero_balance_state": None,
                "android_build_type": "release",
                "accounts_list": [],
                "is_oauth_without_permission": 0,
                "ig_android_qe_device_id": device,
                "gms_incoming_call_retriever_eligibility": "client_not_supported",
                "search_screen_type": "email_or_username",
                "is_whatsapp_installed": 1,
                "lois_settings": {"lois_token": ""},
                "ig_vetted_device_nonce": None,
                "headers_infra_flow_id": "",
                "fetched_email_list": [],
            },
            "server_params": {
                "event_request_id": str(uuid.uuid4()),
                "is_from_logged_out": 0,
                "layered_homepage_experiment_group": None,
                "device_id": android,
                "login_surface": "login_home",
                "waterfall_id": waterfall,
                "INTERNAL__latency_qpl_instance_id": 63987980400102.0,
                "is_platform_login": 0,
                "context_data": "",
                "login_entry_point": "logged_out",
                "INTERNAL__latency_qpl_marker_id": 36707139,
                "family_device_id": family,
                "offline_experiment_group": "caa_iteration_v3_perf_ig_4",
                "access_flow_version": "pre_mt_behavior",
                "is_from_logged_in_switcher": 0,
                "qe_device_id": device,
            },
        }
        payload = {
            "params": json.dumps(params),
            "bk_client_context": json.dumps({
                "bloks_version": "5e47baf35c5a270b44c8906c8b99063564b30ef69779f3dee0b828bee2e4ef5b",
                "styles_id": "instagram",
            }),
            "bloks_versioning_id": "5e47baf35c5a270b44c8906c8b99063564b30ef69779f3dee0b828bee2e4ef5b",
        }
        headers = {
            "User-Agent": "Instagram 320.0.0.34.109 Android (33/13; 420dpi; 1080x2340; samsung; SM-A546B; a54x; exynos1380; en_US; 465123678)",
            "accept-language": "en-IN, en-US",
            "x-bloks-version-id": "5e47baf35c5a270b44c8906c8b99063564b30ef69779f3dee0b828bee2e4ef5b",
            "x-fb-friendly-name": "IgApi: bloks/async_action/com.bloks.www.caa.ar.search.async/",
            "x-ig-android-id": android,
            "x-ig-app-id": "567067343352427",
            "x-ig-app-locale": "en_IN",
            "x-ig-client-endpoint": "com.bloks.www.caa.ar.search",
            "x-ig-device-id": device,
            "x-ig-family-device-id": family,
            "x-ig-timezone-offset": str(int(datetime.now().astimezone().utcoffset().total_seconds())),
            "x-mid": base64.urlsafe_b64encode(secrets.token_bytes(18)).decode().rstrip("="),
            "x-pigeon-rawclienttime": str(time.time()),
            "x-pigeon-session-id": f"UFS-{uuid.uuid4()}-0",
        }
        try:
            r = requests.post(url, data=payload, headers=headers, timeout=20)
            return email in r.text
        except Exception:
            return False

    def get_user_data(self, user_id: int) -> dict[str, Any] | None:
        if not self._ensure_tokens():
            return None
        url = "https://www.instagram.com/api/graphql"
        headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36",
            "Content-Type": "application/x-www-form-urlencoded",
            "x-bloks-version-id": "f0fd53409d7667526e529854656fe20159af8b76db89f40c333e593b51a2ce10",
            "x-ig-app-id": "936619743392459",
            "x-fb-lsd": self.lsd or "",
            "x-csrftoken": self.csrf or "",
            "x-fb-friendly-name": "PolarisProfilePageContentQuery",
            "sec-ch-ua-platform": '"Android"',
            "origin": "https://www.instagram.com",
            "sec-fetch-site": "same-origin",
        }
        cookies = {"rur": '"HIL\\0545636887483\\0541808136332:01fe43b89fcef61b8a466bfa81acf2b1bbab08f406fc99b1da8b7d889fa68683a3364c43"'}
        variables = {
            "enable_integrity_filters": True,
            "id": str(user_id),
            "__relay_internal__pv__PolarisCannesGuardianExperienceEnabledrelayprovider": True,
            "__relay_internal__pv__PolarisCASB976ProfileEnabledrelayprovider": False,
            "__relay_internal__pv__PolarisWebSchoolsEnabledrelayprovider": False,
            "__relay_internal__pv__PolarisRepostsConsumptionEnabledrelayprovider": False,
        }
        payload = {
            "lsd": self.lsd,
            "fb_api_caller_class": "RelayModern",
            "fb_api_req_friendly_name": "PolarisProfilePageContentQuery",
            "variables": json.dumps(variables),
            "server_timestamps": "true",
            "doc_id": self.doc_id,
        }
        try:
            r = self.session.post(url, headers=headers, data=payload, cookies=cookies, timeout=20)
            if r.status_code == 200:
                j = r.json()
                user = j.get("data", {}).get("user")
                if user and user.get("username"):
                    return user
        except Exception:
            pass
        return None


def pk_to_year(pk: Any) -> str:
    ranges = [
        (1, 5000000, 2010), (5000001, 17750000, 2011),
        (17750001, 279760000, 2012), (279760001, 900990000, 2013),
        (900990001, 1629010000, 2014), (1629010001, 2369359761, 2015),
        (2369359762, 4239516754, 2016), (4239516755, 6345108209, 2017),
        (6345108210, 10016232395, 2018), (10016232396, 27238602159, 2019),
        (27238602160, 43464475395, 2020), (43464475395, 50289297647, 2021),
        (50289297647, 57464707082, 2022), (57464707082, 63313426938, 2023),
        (63313426938, 70134323896, 2024), (70313426938, 78313496938, 2025),
    ]
    try:
        pk = int(pk)
        for low, high, y in ranges:
            if low <= pk <= high:
                return str(y)
    except Exception:
        pass
    return "Unknown"


# ──────────────────────────────────────────────────────────────────────────────
class Hi2Checker:
    """hi2.in custom-address availability.

    Polarity matches the working script: a body containing "already taken" is
    a hit (unregistered + claimable). Flip _HI2_FLIP if the endpoint's wording
    ever inverts.
    """

    ENDPOINT = "https://hi2.in/api/custom"
    SITE_KEY = "6LfEUPkgAAAAAKTgbMoewQkWBEQhO2VPL4QviKct"
    SITE_CO = "aHR0cHM6Ly9oaTIuaW46NDQz"
    SITE_V = "XrIDux0s7SoNe6_IHkjGC92W"
    _HI2_FLIP = False
    _HIT_MARKERS = ("already taken",)

    def __init__(self):
        self._sess = requests.Session()
        self._sess.headers.update({
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json, text/plain, */*",
            "authorization": "Basic bnVsbA==",
            "Content-Type": "application/x-www-form-urlencoded",
        })
        self._lock = threading.Lock()
        self._token = ""
        self._token_at = 0.0
        self._token_ttl = 80.0

    def _recaptcha(self) -> str:
        with self._lock:
            if self._token and (time.time() - self._token_at) < self._token_ttl:
                return self._token
        token = ""
        try:
            r = self._sess.get(
                "https://www.google.com/recaptcha/api2/anchor",
                params={
                    "ar": 1, "k": self.SITE_KEY, "co": self.SITE_CO,
                    "hl": "en", "v": self.SITE_V, "size": "invisible",
                },
                headers={
                    "Referer": "https://hi2.in/api/custom",
                    "Content-Type": "application/x-www-form-urlencoded",
                },
                timeout=15,
            )
            marker = 'recaptcha-token" value="'
            if marker in r.text:
                token = r.text.split(marker)[1].split('"')[0]
        except Exception:
            pass
        if token:
            with self._lock:
                self._token, self._token_at = token, time.time()
        return token

    def check_available(self, email: str) -> bool:
        local, _, dom = email.partition("@")
        data = {"domain": local, "prefix": dom, "recaptcha": self._recaptcha()}
        try:
            r = self._sess.post(self.ENDPOINT, data=data, timeout=20)
        except Exception:
            return False
        low = (r.text or "").lower()
        hit = any(m in low for m in self._HIT_MARKERS)
        return hit ^ self._HI2_FLIP


# ──────────────────────────────────────────────────────────────────────────────
class TelegmailChecker:
    """telegmail availability — a hit when Instagram does not own the address."""

    def __init__(self, instagram: InstagramChecker):
        self._insta = instagram

    def check_available(self, email: str) -> bool:
        try:
            resp = self._insta.check_email(email)
            return bool(resp)
        except Exception:
            return False