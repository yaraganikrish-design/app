package com.uploadbench.mobile;

final class QueuePolicy {
    static final String DRAFT="draft",SHARED="share_opened",CONFIRMED="confirmed_manually",DEFERRED="deferred",SENDING="direct_sending",UNKNOWN="direct_unknown",API_PUBLISHED="published_api",API_DRAFT="draft_api";
    static boolean completed(String s){return CONFIRMED.equals(s)||API_PUBLISHED.equals(s);}
    static boolean locked(String s){return SENDING.equals(s)||UNKNOWN.equals(s)||API_PUBLISHED.equals(s)||API_DRAFT.equals(s)||CONFIRMED.equals(s);}
    static String share(String state) {
        if(!DRAFT.equals(state)&&!SHARED.equals(state)&&!DEFERRED.equals(state))throw new IllegalStateException("Reset confirmation before another share.");
        return SHARED;
    }
    static String confirm(String state) {
        if(!SHARED.equals(state))throw new IllegalStateException("Confirm only after opening the share workflow and verifying actual publication.");
        return CONFIRMED;
    }
}
