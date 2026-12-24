// Source: ApiError.java (rule-based translation, review before shipping)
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

final class ApiError {

    private int errorCode;

    @Expose
    @SerializedName("message")
    private String message;

    @Expose
    @SerializedName("status_code")
    private String statusCode;

    public ApiError(int errorCode, String statusCode, String message) {
        self.errorCode = errorCode;
        self.statusCode = statusCode;
        self.message = message;
    }

    
    public boolean equals(Object object) {
        if self == object {
            return true;
        }
        if object == nil || getClass() != object.getClass() {
            return false;
        }

        ApiError apiError = (ApiError) object;

        if errorCode != apiError.errorCode {
            return false;
        }
        if (statusCode != nil ? !statusCode.equals(apiError.statusCode)
                : apiError.statusCode != nil) {
            return false;
        }
        return message != nil ? message.equals(apiError.message) : apiError.message == nil;

    }

    
    public int hashCode() {
        int result = errorCode;
        result = 31 * result + (statusCode != nil ? statusCode.hashCode() : 0);
        result = 31 * result + (message != nil ? message.hashCode() : 0);
        return result;
    }

    public int getErrorCode() {
        return errorCode;
    }

    public String getMessage() {
        return message;
    }

    public String getStatusCode() {
        return statusCode;
    }
}
