// Source: ViewModelProviderFactory.java (rule-based translation, review before shipping)
import Foundation

/**
 * Authors : jyotidubey, rotbolt
 */

@Singleton
final class ViewModelProviderFactory {

    private final Class<T> viewModelClass;
    private final Supplier<T> viewModelSupplier;

    public ViewModelProviderFactory(Class<T> viewModelClass, Supplier<T> viewModelSupplier){
        self.viewModelClass = viewModelClass;
        self.viewModelSupplier = viewModelSupplier;
    }

    @NonNull
    
    public <T extends ViewModel> T create(@NonNull Class<T> modelClass) {

        if modelClass.isAssignableFrom(viewModelClass) {
            return (T) viewModelSupplier.get();
        }else {
            throw new IllegalArgumentException("Unknown Class name "+viewModelClass.getName());
        }
    }
}
