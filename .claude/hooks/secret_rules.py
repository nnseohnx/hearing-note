"""커밋 전 비밀값 검사 규칙 (guard.py 가 읽는다).

이 파일의 규칙은 gitleaks 의 기본 규칙 파일에서 이 프로젝트에 필요한 것만 골라 옮긴 것이다.
    원본: https://github.com/gitleaks/gitleaks  config/gitleaks.toml  (v8.30.1)
    라이선스: MIT, Copyright (c) 2019 Zachary Rice  (전문은 같은 폴더의 LICENSE-gitleaks)

원본과 다른 점
    - 규칙 222개 중 16개만 가져왔다(Anthropic · OpenAI · AWS · GitHub · Slack · Google 키, JWT, 개인 키, 이름으로 찾는 일반 규칙).
    - TOML 을 파이썬 값으로 옮겼다. 정규식은 아래 두 곳 말고는 원본 글자 그대로다.
        private-key : 원본은 여러 줄에 걸친 키 전체를 잡는다. 여기서는 한 줄씩 보므로 시작 줄(-----BEGIN … PRIVATE KEY-----)만 본다.
        전역 예외   : `^/Users/(?i)…` 를 파이썬이 읽을 수 있게 `(?i:…)` 로 바꿨다.
    - 가져오지 않은 것: generic-api-key 의 낱말 목록(stopwords 1,446개)과 줄바꿈을 넘어 보는 예외 두 갈래,
      gcp-api-key 의 공개 예시 키 목록, 경로 조건이 붙은 규칙별 예외.
      그래서 generic-api-key 는 원본보다 조금 더 자주 걸릴 수 있다. 잘못 걸린 줄은 끝에 `gitleaks:allow` 를 적는다.

규칙을 고치거나 새 버전으로 바꿀 때는 .claude/skills/THIRD_PARTY.md 의 줄도 같이 고친다.
"""

RULES = [
    {
        "id": 'anthropic-api-key',
        "regex": r'''\b(sk-ant-api03-[a-zA-Z0-9_\-]{93}AA)(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 0,
        "keywords": ('sk-ant-api03',),
    },
    {
        "id": 'anthropic-admin-api-key',
        "regex": r'''\b(sk-ant-admin01-[a-zA-Z0-9_\-]{93}AA)(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 0,
        "keywords": ('sk-ant-admin01',),
    },
    {
        "id": 'openai-api-key',
        "regex": r'''\b(sk-(?:proj|svcacct|admin)-(?:[A-Za-z0-9_-]{74}|[A-Za-z0-9_-]{58})T3BlbkFJ(?:[A-Za-z0-9_-]{74}|[A-Za-z0-9_-]{58})\b|sk-[a-zA-Z0-9]{20}T3BlbkFJ[a-zA-Z0-9]{20})(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 3,
        "keywords": ('t3blbkfj',),
    },
    {
        "id": 'aws-access-token',
        "regex": r'''\b((?:A3T[A-Z0-9]|AKIA|ASIA|ABIA|ACCA)[A-Z2-7]{16})\b''',
        "entropy": 3,
        "keywords": ('a3t', 'akia', 'asia', 'abia', 'acca'),
        "allow_secret": (r'''.+EXAMPLE$''', ),
    },
    {
        "id": 'github-pat',
        "regex": r'''ghp_[0-9a-zA-Z]{36}''',
        "entropy": 3,
        "keywords": ('ghp_',),
    },
    {
        "id": 'github-fine-grained-pat',
        "regex": r'''github_pat_\w{82}''',
        "entropy": 3,
        "keywords": ('github_pat_',),
    },
    {
        "id": 'github-oauth',
        "regex": r'''gho_[0-9a-zA-Z]{36}''',
        "entropy": 3,
        "keywords": ('gho_',),
    },
    {
        "id": 'github-app-token',
        "regex": r'''(?:ghu|ghs)_[0-9a-zA-Z]{36}''',
        "entropy": 3,
        "keywords": ('ghu_', 'ghs_'),
    },
    {
        "id": 'slack-bot-token',
        "regex": r'''xoxb-[0-9]{10,13}-[0-9]{10,13}[a-zA-Z0-9-]*''',
        "entropy": 3,
        "keywords": ('xoxb',),
    },
    {
        "id": 'slack-user-token',
        "regex": r'''xox[pe](?:-[0-9]{10,13}){3}-[a-zA-Z0-9-]{28,34}''',
        "entropy": 2,
        "keywords": ('xoxp-', 'xoxe-'),
    },
    {
        "id": 'slack-app-token',
        "regex": r'''(?i)xapp-\d-[A-Z0-9]+-\d+-[a-z0-9]+''',
        "entropy": 2,
        "keywords": ('xapp',),
    },
    {
        "id": 'slack-webhook-url',
        "regex": r'''(?:https?://)?hooks.slack.com/(?:services|workflows|triggers)/[A-Za-z0-9+/]{43,56}''',
        "entropy": 0,
        "keywords": ('hooks.slack.com',),
    },
    {
        "id": 'gcp-api-key',
        "regex": r'''\b(AIza[\w-]{35})(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 4,
        "keywords": ('aiza',),
    },
    {
        "id": 'jwt',
        "regex": r'''\b(ey[a-zA-Z0-9]{17,}\.ey[a-zA-Z0-9\/\\_-]{17,}\.(?:[a-zA-Z0-9\/\\_-]{10,}={0,2})?)(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 3,
        "keywords": ('ey',),
    },
    {
        "id": 'private-key',
        "regex": r'''(?i)-----BEGIN[ A-Z0-9_-]{0,100}PRIVATE KEY(?: BLOCK)?-----''',
        "entropy": 0,
        "keywords": ('-----begin',),
    },
    {
        "id": 'generic-api-key',
        "regex": r'''(?i)[\w.-]{0,50}?(?:access|auth|(?-i:[Aa]pi|API)|credential|creds|key|passw(?:or)?d|secret|token)(?:[ \t\w.-]{0,20})[\s'"]{0,3}(?:=|>|:{1,3}=|\|\||:|=>|\?=|,)[\x60'"\s=]{0,5}([\w.=-]{10,150}|[a-z0-9][a-z0-9+/]{11,}={0,3})(?:[\x60'"\s;]|\\[nr]|$)''',
        "entropy": 3.5,
        "keywords": ('access', 'api', 'auth', 'key', 'credential', 'creds', 'passwd', 'password', 'secret', 'token'),
        "allow_secret": (r'''^[a-zA-Z_.-]+$''', ),
        "allow_match": (r'''(?i)(?:access(?:ibility|or)|access[_.-]?id|random[_.-]?access|api[_.-]?(?:id|name|version)|rapid|capital|[a-z0-9-]*?api[a-z0-9-]*?:jar:|author|X-MS-Exchange-Organization-Auth|Authentication-Results|(?:credentials?[_.-]?id|withCredentials)|(?:bucket|foreign|hot|idx|natural|primary|pub(?:lic)?|schema|sequence)[_.-]?key|(?:turkey)|key[_.-]?(?:alias|board|code|frame|id|length|mesh|name|pair|press(?:ed)?|ring|selector|signature|size|stone|storetype|word|up|down|left|right)|key[_.-]?vault[_.-]?(?:id|name)|keyVaultToStoreSecrets|key(?:store|tab)[_.-]?(?:file|path)|issuerkeyhash|(?-i:[DdMm]onkey|[DM]ONKEY)|keying|(?:secret)[_.-]?(?:length|name|size)|UserSecretsId|(?:csrf)[_.-]?token|(?:io\.jsonwebtoken[ \t]?:[ \t]?[\w-]+)|(?:api|credentials|token)[_.-]?(?:endpoint|ur[il])|public[_.-]?token|(?:key|token)[_.-]?file)''', ),
        "allow_line": (r'''--mount=type=secret,''', r'''import[ \t]+{[ \t\w,]+}[ \t]+from[ \t]+['"][^'"]+['"]''', ),
    },
]

# 어느 규칙에서든 값이 이런 모양이면 비밀값이 아니다 (true, $VAR, ${VAR}, {{ x }}, %VAR%, /usr/bin/… 등)
GLOBAL_ALLOW_SECRET = (r'''(?i)^true|false|null$''', r'''^(?i:a+|b+|c+|d+|e+|f+|g+|h+|i+|j+|k+|l+|m+|n+|o+|p+|q+|r+|s+|t+|u+|v+|w+|x+|y+|z+|\*+|\.+)$''', r'''^\$(?:\d+|{\d+})$''', r'''^\$(?:[A-Z_]+|[a-z_]+)$''', r'''^\${(?:[A-Z_]+|[a-z_]+)}$''', r'''^\{\{[ \t]*[\w ().|]+[ \t]*}}$''', r'''^\$\{\{[ \t]*(?:(?:env|github|secrets|vars)(?:\.[A-Za-z]\w+)+[\w "'&./=|]*)[ \t]*}}$''', r'''^%(?:[A-Z_]+|[a-z_]+)%$''', r'''^%[+\-# 0]?[bcdeEfFgGoOpqstTUvxX]$''', r'''^\{\d{0,2}}$''', r'''^@(?:[A-Z_]+|[a-z_]+)@$''', r'''^/Users/(?i:[a-z0-9]+)/[\w .-/]+$''', r'''^/(?:bin|etc|home|opt|tmp|usr|var)/[\w ./-]+$''', )

# 이런 경로의 파일은 검사하지 않는다 (그림 · 글꼴 · 잠금 파일 · 설치된 패키지 등)
GLOBAL_ALLOW_PATHS = (r'''gitleaks\.toml''', r'''(?i)\.(?:bmp|gif|jpe?g|png|svg|tiff?)$''', r'''(?i)\.(?:eot|[ot]tf|woff2?)$''', r'''(?i)\.(?:docx?|xlsx?|pdf|bin|socket|vsidx|v2|suo|wsuo|.dll|pdb|exe|gltf)$''', r'''go\.(?:mod|sum|work(?:\.sum)?)$''', r'''(?:^|/)vendor/modules\.txt$''', r'''(?:^|/)vendor/(?:github\.com|golang\.org/x|google\.golang\.org|gopkg\.in|istio\.io|k8s\.io|sigs\.k8s\.io)(?:/.*)?$''', r'''(?:^|/)gradlew(?:\.bat)?$''', r'''(?:^|/)gradle\.lockfile$''', r'''(?:^|/)mvnw(?:\.cmd)?$''', r'''(?:^|/)\.mvn/wrapper/MavenWrapperDownloader\.java$''', r'''(?:^|/)node_modules(?:/.*)?$''', r'''(?:^|/)(?:deno\.lock|npm-shrinkwrap\.json|package-lock\.json|pnpm-lock\.yaml|yarn\.lock)$''', r'''(?:^|/)bower_components(?:/.*)?$''', r'''(?:^|/)(?:angular|bootstrap|jquery(?:-?ui)?|plotly|swagger-?ui)[a-zA-Z0-9.-]*(?:\.min)?\.js(?:\.map)?$''', r'''(?:^|/)javascript\.json$''', r'''(?:^|/)(?:Pipfile|poetry)\.lock$''', r'''(?i)(?:^|/)(?:v?env|virtualenv)/lib(?:64)?(?:/.*)?$''', r'''(?i)(?:^|/)(?:lib(?:64)?/python[23](?:\.\d{1,2})+|python/[23](?:\.\d{1,2})+/lib(?:64)?)(?:/.*)?$''', r'''(?i)(?:^|/)[a-z0-9_.]+-[0-9.]+\.dist-info(?:/.+)?$''', r'''(?:^|/)vendor/(?:bundle|ruby)(?:/.*?)?$''', r'''\.gem$''', r'''verification-metadata\.xml''', r'''Database.refactorlog''', r'''(?:^|/)\.git$''', )

GLOBAL_STOPWORDS = ('014df517-39d1-4453-b7b3-9930c563627c', 'abcdefghijklmnopqrstuvwxyz')
