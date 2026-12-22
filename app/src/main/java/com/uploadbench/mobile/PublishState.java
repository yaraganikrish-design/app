package com.uploadbench.mobile;

public final class PublishState {
    public enum Status {
        DRAFT, HANDED_OFF, USER_CONFIRMED
    }
    private PublishState() {}
    public static Status handoff(Status s) {
        if (s == Status.USER_CONFIRMED) throw new IllegalStateException("Already confirmed; reset explicitly before sharing again.");
        return Status.HANDED_OFF;
    }
    public static Status confirm(Status s) {
        if (s != Status.HANDED_OFF) throw new IllegalStateException("Share first and verify the platform result.");
        return Status.USER_CONFIRMED;
    }
    public static Status reset() { return Status.DRAFT; }
    public static String label(Status s) {
        switch (s) {
            case HANDED_OFF: return "Share opened · not verified";
            case USER_CONFIRMED: return "Confirmed by you";
            default: return "Ready to prepare";
        }
    }
}
