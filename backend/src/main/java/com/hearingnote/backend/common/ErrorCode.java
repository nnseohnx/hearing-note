package com.hearingnote.backend.common;

import org.springframework.http.HttpStatus;

/**
 * Backend가 스스로 만드는 오류의 종류. (API 명세의 "HTTP 상태 - code" 표와 같다)
 * 기본 안내 문장은 사용자가 화면에서 그대로 읽어도 되는 쉬운 한국어로 쓴다.
 *
 * <p>PDF_READ_FAILED(422)처럼 Core가 알려 주는 오류는 Core의 code와 message를 그대로 옮기므로 여기에 없다.
 */
public enum ErrorCode {

    INVALID_REQUEST(HttpStatus.BAD_REQUEST, "요청 형식이 올바르지 않습니다."),
    UNAUTHORIZED(HttpStatus.UNAUTHORIZED, "로그인이 필요합니다."),
    NOT_FOUND(HttpStatus.NOT_FOUND, "요청한 주소를 찾을 수 없습니다."),
    FILE_TOO_LARGE(HttpStatus.PAYLOAD_TOO_LARGE, "파일이 너무 큽니다. 250MB 이하의 파일을 올려 주세요."),
    CORE_ERROR(HttpStatus.BAD_GATEWAY, "분석 서버에서 문제가 생겼습니다. 잠시 뒤 다시 시도해 주세요."),
    CORE_TIMEOUT(HttpStatus.GATEWAY_TIMEOUT, "분석이 제한 시간 안에 끝나지 않았습니다. 잠시 뒤 다시 시도해 주세요."),
    INTERNAL_ERROR(HttpStatus.INTERNAL_SERVER_ERROR, "서버에서 문제가 생겼습니다. 잠시 뒤 다시 시도해 주세요.");

    private final HttpStatus status;
    private final String defaultMessage;

    ErrorCode(HttpStatus status, String defaultMessage) {
        this.status = status;
        this.defaultMessage = defaultMessage;
    }

    public HttpStatus status() {
        return status;
    }

    public String defaultMessage() {
        return defaultMessage;
    }
}
