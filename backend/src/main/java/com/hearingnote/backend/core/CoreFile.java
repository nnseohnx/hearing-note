package com.hearingnote.backend.core;

import org.springframework.http.MediaType;

/**
 * Core에서 받은 파일 하나.
 *
 * @param bytes              파일 내용
 * @param contentType        파일 종류 (예: text/html, image/jpeg)
 * @param contentDisposition Core가 보낸 Content-Disposition 값. 보내지 않았으면 null
 */
public record CoreFile(byte[] bytes, MediaType contentType, String contentDisposition) {
}
