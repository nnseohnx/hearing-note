package com.hearingnote.backend;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * Backend 서버를 시작하는 곳.
 * 이 서버는 브라우저의 요청을 받아 Core(파이썬 분석 서버)에 그대로 전달하는 얇은 통로다.
 */
@SpringBootApplication
public class HearingNoteBackendApplication {

    public static void main(String[] args) {
        SpringApplication.run(HearingNoteBackendApplication.class, args);
    }
}
