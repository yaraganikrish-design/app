package com.uploadbench.mobile;

final class QueuePolicy {
    static final String DRAFT="draft",SHARED="share_opened",CONFIRMED="confirmed_manually",DEFERRED="deferred";
    static String share(String state) {
        if(!DRAFT.equals(state)&&!SHARED.equals(state)&&!DEFERRED.equals(state))throw new IllegalStateException("Reset confirmation before another share.");
        return SHARED;
    }
    static String confirm(String state) {
        if(!SHARED.equals(state))throw new IllegalStateException("Confirm only after opening the share workflow and verifying actual publication.");
        return CONFIRMED;
    }
}
