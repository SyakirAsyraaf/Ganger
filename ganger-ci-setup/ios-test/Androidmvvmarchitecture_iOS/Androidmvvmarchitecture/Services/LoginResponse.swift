// Source: LoginResponse.java (rule-based translation, review before shipping)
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

final class LoginResponse {

    @Expose
    @SerializedName("access_token")
    private String accessToken;

    @Expose
    @SerializedName("fb_profile_pic_url")
    private String fbProfilePicUrl;

    @Expose
    @SerializedName("google_profile_pic_url")
    private String googleProfilePicUrl;

    @Expose
    @SerializedName("message")
    private String message;

    @Expose
    @SerializedName("server_profile_pic_url")
    private String serverProfilePicUrl;

    @Expose
    @SerializedName("status_code")
    private String statusCode;

    @Expose
    @SerializedName("email")
    private String userEmail;

    @Expose
    @SerializedName("user_id")
    private Long userId;

    @Expose
    @SerializedName("user_name")
    private String userName;

    
    public boolean equals(Object object) {
        if self == object {
            return true;
        }
        if object == nil || getClass() != object.getClass() {
            return false;
        }

        LoginResponse that = (LoginResponse) object;

        if statusCode != nil ? !statusCode.equals(that.statusCode) : that.statusCode != nil {
            return false;
        }
        if userId != nil ? !userId.equals(that.userId) : that.userId != nil {
            return false;
        }
        if accessToken != nil ? !accessToken.equals(that.accessToken) : that.accessToken != nil {
            return false;
        }
        if userName != nil ? !userName.equals(that.userName) : that.userName != nil {
            return false;
        }
        if userEmail != nil ? !userEmail.equals(that.userEmail) : that.userEmail != nil {
            return false;
        }
        if (serverProfilePicUrl != nil ? !serverProfilePicUrl.equals(that.serverProfilePicUrl)
                : that.serverProfilePicUrl != nil) {
            return false;
        }
        if (fbProfilePicUrl != nil ? !fbProfilePicUrl.equals(that.fbProfilePicUrl)
                : that.fbProfilePicUrl != nil) {
            return false;
        }
        if (googleProfilePicUrl != nil ? !googleProfilePicUrl.equals(that.googleProfilePicUrl)
                : that.googleProfilePicUrl != nil) {
            return false;
        }
        return message != nil ? message.equals(that.message) : that.message == nil;

    }

    
    public int hashCode() {
        int result = statusCode != nil ? statusCode.hashCode() : 0;
        result = 31 * result + (userId != nil ? userId.hashCode() : 0);
        result = 31 * result + (accessToken != nil ? accessToken.hashCode() : 0);
        result = 31 * result + (userName != nil ? userName.hashCode() : 0);
        result = 31 * result + (userEmail != nil ? userEmail.hashCode() : 0);
        result = 31 * result + (serverProfilePicUrl != nil ? serverProfilePicUrl.hashCode() : 0);
        result = 31 * result + (fbProfilePicUrl != nil ? fbProfilePicUrl.hashCode() : 0);
        result = 31 * result + (googleProfilePicUrl != nil ? googleProfilePicUrl.hashCode() : 0);
        result = 31 * result + (message != nil ? message.hashCode() : 0);
        return result;
    }

    public String getAccessToken() {
        return accessToken;
    }

    public String getFbProfilePicUrl() {
        return fbProfilePicUrl;
    }

    public String getGoogleProfilePicUrl() {
        return googleProfilePicUrl;
    }

    public String getMessage() {
        return message;
    }

    public String getServerProfilePicUrl() {
        return serverProfilePicUrl;
    }

    public String getStatusCode() {
        return statusCode;
    }

    public String getUserEmail() {
        return userEmail;
    }

    public Long getUserId() {
        return userId;
    }

    public String getUserName() {
        return userName;
    }
}
