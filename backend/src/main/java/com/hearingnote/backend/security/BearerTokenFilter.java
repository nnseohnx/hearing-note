package com.hearingnote.backend.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hearingnote.backend.common.CommonResponse;
import com.hearingnote.backend.common.ErrorCode;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.server.RequestPath;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import org.springframework.web.util.pattern.PathPattern;
import org.springframework.web.util.pattern.PathPatternParser;

/**
 * 도구 주소(/api/tools/hearing-note/**)로 오는 요청에 Bearer 토큰이 붙어 있는지 확인한다.
 *
 * <p><b>확인 필요:</b> 여기서는 토큰이 "있는지"만 본다. 토큰이 진짜인지(서명 검증)는
 * 서비스 공통 보안 설정이 맡는다고 가정했다. 누가 검증하는지 확정되면 이 클래스를 고친다.
 *
 * <p>토큰 값은 로그에 남기지도, 응답에 되돌려 보내지도 않는다.
 */
@Component
public class BearerTokenFilter extends OncePerRequestFilter {

    /** 검사할 주소. 컨트롤러와 같은 방법으로 비교해서, 주소를 살짝 바꿔 검사를 피하는 일을 막는다. */
    private static final PathPattern PROTECTED_PATH =
            PathPatternParser.defaultInstance.parse("/api/tools/hearing-note/**");

    /** "Bearer " 뒤에 토큰 글자가 1자 이상 있는 모양 (토큰에 쓸 수 있는 글자만 허용, 대소문자 구분 없음) */
    private static final Pattern BEARER_HEADER =
            Pattern.compile("^Bearer +[A-Za-z0-9\\-._~+/]+=*$", Pattern.CASE_INSENSITIVE);

    private final boolean requireAuth;
    private final ObjectMapper objectMapper;

    public BearerTokenFilter(
            @Value("${hearing-note.require-auth}") boolean requireAuth,
            ObjectMapper objectMapper) {
        this.requireAuth = requireAuth;
        this.objectMapper = objectMapper;
    }

    /** 인증 검사를 껐거나(내 컴퓨터에서 개발할 때) 도구 주소가 아니면 검사하지 않는다. */
    @Override
    protected boolean shouldNotFilter(HttpServletRequest request) {
        if (!requireAuth) {
            return true;
        }
        RequestPath path = RequestPath.parse(request.getRequestURI(), request.getContextPath());
        return !PROTECTED_PATH.matches(path.pathWithinApplication());
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {

        String header = request.getHeader(HttpHeaders.AUTHORIZATION);
        if (header == null || !BEARER_HEADER.matcher(header.trim()).matches()) {
            writeUnauthorized(response);
            return;
        }
        chain.doFilter(request, response);
    }

    /** 401과 함께 다른 오류와 같은 모양의 실패 응답(JSON)을 보낸다. */
    private void writeUnauthorized(HttpServletResponse response) throws IOException {
        ErrorCode errorCode = ErrorCode.UNAUTHORIZED;
        response.setStatus(errorCode.status().value());
        response.setHeader(HttpHeaders.WWW_AUTHENTICATE, "Bearer");
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        objectMapper.writeValue(
                response.getWriter(),
                CommonResponse.fail(errorCode.name(), errorCode.defaultMessage(), null));
    }
}
