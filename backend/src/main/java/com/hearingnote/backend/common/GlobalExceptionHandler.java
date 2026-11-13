package com.hearingnote.backend.common;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.multipart.MultipartException;
import org.springframework.web.multipart.support.MissingServletRequestPartException;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

/**
 * 모든 실패를 한 가지 모양(CommonResponse.Failure)의 JSON으로 바꿔 주는 곳.
 * 오류의 자세한 내용(스택, 내부 주소)은 서버 로그에만 남기고 사용자에게는 보내지 않는다.
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /** 우리가 직접 던진 예외, 또는 Core가 알려 준 오류: 담긴 상태·code·message 그대로 */
    @ExceptionHandler(ApiException.class)
    public ResponseEntity<CommonResponse.Failure> handleApiException(ApiException e) {
        return failure(e.getStatus().value(), e.getCode(), e.getMessage());
    }

    /** 올린 파일이 250MB를 넘음 → 413 */
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<CommonResponse.Failure> handleTooLarge(MaxUploadSizeExceededException e) {
        return failure(ErrorCode.FILE_TOO_LARGE);
    }

    /**
     * 요청 모양이 잘못됨(파일·값이 빠짐, 업로드 형식이 깨짐, 허용하지 않는 방식) → 400.
     * 명세의 오류 표에 405·415가 없어서 "요청이 잘못됨"인 400으로 모았다.
     */
    @ExceptionHandler({
            MissingServletRequestPartException.class,
            ServletRequestBindingException.class,
            MultipartException.class,
            HttpRequestMethodNotSupportedException.class,
            HttpMediaTypeNotSupportedException.class,
            HttpMediaTypeNotAcceptableException.class
    })
    public ResponseEntity<CommonResponse.Failure> handleBadRequest(Exception e) {
        log.debug("잘못된 요청: {}", e.getMessage());
        return failure(ErrorCode.INVALID_REQUEST);
    }

    /** 없는 주소 → 404 */
    @ExceptionHandler({NoHandlerFoundException.class, NoResourceFoundException.class})
    public ResponseEntity<CommonResponse.Failure> handleNotFound(Exception e) {
        return failure(ErrorCode.NOT_FOUND);
    }

    /** 그 밖의 모든 오류 → 500. 원인은 로그에만 남기고, 사용자에게는 일반 안내 문장만 보낸다. */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<CommonResponse.Failure> handleUnexpected(Exception e) {
        log.error("처리하지 못한 오류가 발생했습니다.", e);
        return failure(ErrorCode.INTERNAL_ERROR);
    }

    private ResponseEntity<CommonResponse.Failure> failure(ErrorCode errorCode) {
        return failure(errorCode.status().value(), errorCode.name(), errorCode.defaultMessage());
    }

    private ResponseEntity<CommonResponse.Failure> failure(int status, String code, String message) {
        // 파일을 내려받는 주소(HTML, 이미지)에서 실패해도 JSON으로 답하도록 형식을 직접 정한다.
        return ResponseEntity.status(status)
                .contentType(MediaType.APPLICATION_JSON)
                .body(CommonResponse.fail(code, message, null));
    }
}
