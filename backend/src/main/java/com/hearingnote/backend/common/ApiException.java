package com.hearingnote.backend.common;

import org.springframework.http.HttpStatusCode;

/**
 * "이 HTTP 상태와 이 code로 실패 응답을 보내 달라"는 뜻의 예외.
 * 어디서든 이 예외를 던지면 GlobalExceptionHandler가 실패 응답(JSON)으로 바꿔 준다.
 */
public class ApiException extends RuntimeException {

    private final HttpStatusCode status;
    private final String code;

    /** Core가 알려 준 상태·code·message를 그대로 옮길 때 쓴다. */
    public ApiException(HttpStatusCode status, String code, String message) {
        super(message);
        this.status = status;
        this.code = code;
    }

    /** 기본 안내 문장을 그대로 쓸 때 */
    public static ApiException of(ErrorCode errorCode) {
        return of(errorCode, errorCode.defaultMessage());
    }

    /** 상황에 맞는 안내 문장을 따로 줄 때 */
    public static ApiException of(ErrorCode errorCode, String message) {
        return new ApiException(errorCode.status(), errorCode.name(), message);
    }

    public HttpStatusCode getStatus() {
        return status;
    }

    public String getCode() {
        return code;
    }
}
