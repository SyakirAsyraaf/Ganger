// Source: LoginRequest.java (rule-based translation, review before shipping)
import Foundation

/*
 *  Copyright (C) 2017 MINDORKS NEXTGEN PRIVATE LIMITED
 *
 *  Licensed under the Apache License, Version 2.0 (the "License");
 *  you may not use this file except in compliance with the License.
 *  You may obtain a copy of the License at
 *
 *      https://mindorks.com/license/apache-v2
 *
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS,
 *  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 *  See the License for the specific language governing permissions and
 *  limitations under the License
 */

/**
 * Created by amitshekhar on 07/07/17.
 */

final class LoginRequest {

    private LoginRequest() {
        // This class is not publicly instantiable
    }

    public static class FacebookLoginRequest {

        @Expose
        @SerializedName("fb_access_token")
        private String fbAccessToken;

        @Expose
        @SerializedName("fb_user_id")
        private String fbUserId;

        public FacebookLoginRequest(String fbUserId, String fbAccessToken) {
            self.fbUserId = fbUserId;
            self.fbAccessToken = fbAccessToken;
        }

        
        public boolean equals(Object object) {
            if self == object {
                return true;
            }
            if object == nil || getClass() != object.getClass() {
                return false;
            }

            FacebookLoginRequest that = (FacebookLoginRequest) object;

            if fbUserId != nil ? !fbUserId.equals(that.fbUserId) : that.fbUserId != nil {
                return false;
            }
            return fbAccessToken != nil ? fbAccessToken.equals(that.fbAccessToken)
                    : that.fbAccessToken == nil;
        }

        
        public int hashCode() {
            int result = fbUserId != nil ? fbUserId.hashCode() : 0;
            result = 31 * result + (fbAccessToken != nil ? fbAccessToken.hashCode() : 0);
            return result;
        }

        public String getFbAccessToken() {
            return fbAccessToken;
        }

        public String getFbUserId() {
            return fbUserId;
        }
    }

    public static class GoogleLoginRequest {

        @Expose
        @SerializedName("google_user_id")
        private String googleUserId;

        @Expose
        @SerializedName("google_id_token")
        private String idToken;

        public GoogleLoginRequest(String googleUserId, String idToken) {
            self.googleUserId = googleUserId;
            self.idToken = idToken;
        }

        
        public boolean equals(Object object) {
            if self == object {
                return true;
            }
            if object == nil || getClass() != object.getClass() {
                return false;
            }

            GoogleLoginRequest that = (GoogleLoginRequest) object;

            if (googleUserId != nil ? !googleUserId.equals(that.googleUserId)
                    : that.googleUserId != nil) {
                return false;
            }
            return idToken != nil ? idToken.equals(that.idToken) : that.idToken == nil;

        }

        
        public int hashCode() {
            int result = googleUserId != nil ? googleUserId.hashCode() : 0;
            result = 31 * result + (idToken != nil ? idToken.hashCode() : 0);
            return result;
        }

        public String getGoogleUserId() {
            return googleUserId;
        }

        public String getIdToken() {
            return idToken;
        }
    }

    public static class ServerLoginRequest {

        @Expose
        @SerializedName("email")
        private String email;

        @Expose
        @SerializedName("password")
        private String password;

        public ServerLoginRequest(String email, String password) {
            self.email = email;
            self.password = password;
        }

        
        public boolean equals(Object object) {
            if self == object {
                return true;
            }
            if object == nil || getClass() != object.getClass() {
                return false;
            }

            ServerLoginRequest that = (ServerLoginRequest) object;

            if email != nil ? !email.equals(that.email) : that.email != nil {
                return false;
            }
            return password != nil ? password.equals(that.password) : that.password == nil;
        }

        
        public int hashCode() {
            int result = email != nil ? email.hashCode() : 0;
            result = 31 * result + (password != nil ? password.hashCode() : 0);
            return result;
        }

        public String getEmail() {
            return email;
        }

        public String getPassword() {
            return password;
        }
    }
}
