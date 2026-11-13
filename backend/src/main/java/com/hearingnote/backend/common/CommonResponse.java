package com.hearingnote.backend.common;

import com.fasterxml.jackson.annotation.JsonInclude;

/**
 * 모든 JSON 응답의 겉모양(공통 응답 형식).
 *
 * <p><b>확인 필요:</b> 서비스가 정한 공통 응답의 정확한 필드를 아직 받지 못했다.
 * 지금 모양은 임시이고, 응답 모양은 <b>이 파일 한 곳에서만</b> 정한다.
 * 형식이 확정되면 이 파일만 고치면 된다. (다른 클래스에서 응답 모양을 따로 만들지 말 것)
 *
 * <ul>
 *   <li>성공: {@code {"success": true, "code": "OK", "message": "...", "data": {...}}}</li>
 *   <li>실패: {@code {"success": false, "code": "...", "message": "...", "payload": null}}</li>
 * </ul>
 */
public sealed interface CommonResponse permits CommonResponse.Success, CommonResponse.Failure {

    String OK_CODE = "OK";
    String OK_MESSAGE = "정상 처리되었습니다.";

    /** 성공 응답. 결과는 data에 담는다. (payload 필드는 없다) */
    record Success<T>(boolean success, String code, String message, T data) implements CommonResponse {
    }

    /**
     * 실패 응답. 추가 정보는 payload에 담는다. (data 필드는 없다)
     * 추가 정보가 없어도 payload를 빼지 않고 null로 내보내야 해서 ALWAYS를 붙였다.
     */
    @JsonInclude(JsonInclude.Include.ALWAYS)
    record Failure(boolean success, String code, String message, Object payload) implements CommonResponse {
    }

    /** 성공 응답 만들기 */
    static <T> Success<T> ok(T data) {
        return new Success<>(true, OK_CODE, OK_MESSAGE, data);
    }

    /** 실패 응답 만들기. 추가 정보가 없으면 payload에 null을 넣는다. */
    static Failure fail(String code, String message, Object payload) {
        return new Failure(false, code, message, payload);
    }
}
