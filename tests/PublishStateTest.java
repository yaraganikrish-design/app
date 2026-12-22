package com.uploadbench.mobile;
public class PublishStateTest {
  public static void main(String[] args){
    if(PublishState.handoff(PublishState.Status.DRAFT)!=PublishState.Status.HANDED_OFF) throw new AssertionError();
    if(PublishState.confirm(PublishState.Status.HANDED_OFF)!=PublishState.Status.USER_CONFIRMED) throw new AssertionError();
    if(PublishState.reset()!=PublishState.Status.DRAFT) throw new AssertionError();
    try { PublishState.confirm(PublishState.Status.DRAFT); throw new AssertionError(); } catch (IllegalStateException ok) {}
    try { PublishState.handoff(PublishState.Status.USER_CONFIRMED); throw new AssertionError(); } catch (IllegalStateException ok) {}
    System.out.println("PASS: five queue-state transition checks.");
  }
}
