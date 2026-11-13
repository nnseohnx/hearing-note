package com.hearingnote.backend.security;

import static org.hamcrest.Matchers.nullValue;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.hearingnote.backend.core.CoreClient;
import com.hearingnote.backend.tool.HearingNoteController;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

/**
 * 인증 검사를 켰을 때(HEARING_NOTE_REQUIRE_AUTH=true) Bearer 토큰이 없으면 막는지 확인한다.
 * 여기 쓰인 토큰은 테스트용 가짜 글자다. 진짜 토큰을 적지 말 것.
 */
@WebMvcTest(controllers = HearingNoteController.class, properties = "hearing-note.require-auth=true")
class BearerTokenFilterTest {

    private static final String PROVIDER = "/api/tools/hearing-note/provider";
    private static final String FAKE_TOKEN = "fake.token-for_test";

    @Autowired
    private MockMvc mockMvc;

    @MockBean
    private CoreClient coreClient;

    @Test
    void 토큰이_없으면_401_UNAUTHORIZED() throws Exception {
        mockMvc.perform(get(PROVIDER))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.success").value(false))
                .andExpect(jsonPath("$.code").value("UNAUTHORIZED"))
                .andExpect(jsonPath("$.message").isNotEmpty())
                .andExpect(jsonPath("$.payload").value(nullValue()));
        verifyNoInteractions(coreClient);
    }

    @Test
    void Bearer_모양이_아니면_401_UNAUTHORIZED() throws Exception {
        for (String badHeader : new String[] {"Basic abcd", "Bearer", "Bearer ", "Bearer a b", FAKE_TOKEN}) {
            mockMvc.perform(get(PROVIDER).header(HttpHeaders.AUTHORIZATION, badHeader))
                    .andExpect(status().isUnauthorized())
                    .andExpect(jsonPath("$.code").value("UNAUTHORIZED"));
        }
        verifyNoInteractions(coreClient);
    }

    @Test
    void 주소를_살짝_바꿔도_검사를_피할_수_없다() throws Exception {
        // %68 은 글자 h 다. 컨트롤러는 이 주소도 같은 주소로 알아듣기 때문에 필터도 똑같이 막아야 한다.
        mockMvc.perform(get(new java.net.URI("/api/tools/%68earing-note/provider")))
                .andExpect(status().isUnauthorized());
        mockMvc.perform(get(new java.net.URI("/api/tools/hearing-note;x=1/provider")))
                .andExpect(status().isUnauthorized());
        verifyNoInteractions(coreClient);
    }

    @Test
    void 토큰이_있으면_통과한다() throws Exception {
        when(coreClient.getJson("/v1/provider"))
                .thenReturn(new ObjectMapper().readTree("{\"provider\": \"Gemini\", \"ai_enabled\": true}"));

        mockMvc.perform(get(PROVIDER).header(HttpHeaders.AUTHORIZATION, "Bearer " + FAKE_TOKEN))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true))
                .andExpect(jsonPath("$.data.provider").value("Gemini"));
    }
}
