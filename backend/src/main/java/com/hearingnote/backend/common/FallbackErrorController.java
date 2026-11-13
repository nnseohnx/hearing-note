package com.hearingnote.backend.common;

import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.boot.web.servlet.error.ErrorController;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 마지막 안전망. GlobalExceptionHandler까지 오지 못한 오류(컨트롤러 밖에서 난 오류)도
 * 스프링 기본 오류 화면 대신 같은 모양의 실패 응답(JSON)으로 답하게 한다.
 */
@RestController
public class FallbackErrorController implements ErrorController {

    @RequestMapping("${server.error.path:/error}")
    public ResponseEntity<CommonResponse.Failure> error(HttpServletRequest request) {
        ErrorCode errorCode = toErrorCode(request.getAttribute(RequestDispatcher.ERROR_STATUS_CODE));
        return ResponseEntity.status(errorCode.status())
                .contentType(MediaType.APPLICATION_JSON)
                .body(CommonResponse.fail(errorCode.name(), errorCode.defaultMessage(), null));
    }

    private ErrorCode toErrorCode(Object statusAttribute) {
        int status = statusAttribute instanceof Integer value ? value : 500;
        if (status == 404) {
            return ErrorCode.NOT_FOUND;
        }
        if (status == 413) {
            return ErrorCode.FILE_TOO_LARGE;
        }
        if (status >= 400 && status < 500) {
            return ErrorCode.INVALID_REQUEST;
        }
        return ErrorCode.INTERNAL_ERROR;
    }
}
